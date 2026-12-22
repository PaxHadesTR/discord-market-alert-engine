import asyncio
import logging
import math
import re
import time
from datetime import datetime
from typing import List, Optional
import aiohttp
import discord
from discord import app_commands
from discord.ext import commands
from app.config import Settings
from app.database.db import AlertRecord
from app.i18n import (
    ENGLISH,
    LEGACY_LANGUAGE,
    CommandTranslator,
    alert_language,
    forced_language,
    interaction_language,
    server_language,
    t,
)
from app.routes.health import _redact_sensitive_text
from app.market_data.symbols import (
    classify_and_normalize,
    get_symbol_autocomplete,
    get_symbol_autocomplete_async,
)
from app.market_data.yahoo import is_valid_yahoo_symbol
from app.services.alert_engine import AutonomousAlertEngine

logger = logging.getLogger(__name__)

MAX_WATCHLIST_ITEMS = 25
WATCHLIST_FETCH_CONCURRENCY = 8
MAX_ALERT_NOTE_LENGTH = 150
MAX_SYMBOL_INPUT_LENGTH = 64
MAX_DISCORD_CONTENT_LENGTH = 2000
MAX_EMBED_TITLE_LENGTH = 256
MAX_EMBED_DESCRIPTION_LENGTH = 4096
MAX_EMBED_FIELD_NAME_LENGTH = 256
MAX_EMBED_FIELD_VALUE_LENGTH = 1024


def _truncate_text(text: str, max_length: int) -> str:
    """Safely truncate text to fit Discord API length budgets."""
    s = str(text)
    if len(s) <= max_length:
        return s
    if max_length <= 3:
        return s[:max_length]
    return s[: max_length - 3].rstrip() + "..."


def _sanitize_mentions(text: str) -> str:
    """Escape @everyone/@here as well as raw <@user>/<@&role> mention syntax."""
    escaped = discord.utils.escape_mentions(str(text))
    return escaped.replace("<@", "<\u200b@")


def format_price(price: Optional[float], lang: str = LEGACY_LANGUAGE) -> str:
    """Format price nicely for both small crypto fractions and large indices."""
    if price is None or isinstance(price, bool) or not isinstance(price, (int, float)) or not math.isfinite(price):
        return t(lang, "price_unavailable")
    if price == 0:
        return "$0.00"
    abs_price = abs(price)
    sign = "-" if price < 0 else ""
    if abs_price >= 1000.0:
        return f"{sign}${abs_price:,.2f}"
    if abs_price >= 1.0:
        return f"{sign}${abs_price:,.4f}"
    if abs_price >= 1e-8:
        formatted = f"{abs_price:.8f}".rstrip("0").rstrip(".")
        return f"{sign}${formatted}"
    formatted = f"{abs_price:.12f}".rstrip("0").rstrip(".")
    if formatted in ("", "0"):
        return f"{sign}${abs_price:.2e}"
    return f"{sign}${formatted}"


async def safe_defer(
    interaction: discord.Interaction,
    ephemeral: bool = False,
    max_retries: int = 3,
    retry_delay: float = 0.35,
) -> bool:
    """Safely defer interaction response with retry on transient proxy (503/timeout) errors."""
    for attempt in range(1, max_retries + 1):
        try:
            if not interaction.response.is_done():
                await interaction.response.defer(ephemeral=ephemeral)
            return True
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            logger.warning(
                "Transient network/proxy error during interaction defer (attempt %d/%d): %s",
                attempt, max_retries, err,
            )
            if attempt < max_retries:
                await asyncio.sleep(retry_delay)
            else:
                logger.error("Exhausted retries deferring interaction %s: %s", interaction.id, err)
                raise
        except Exception:
            raise
    return False


async def safe_followup_send(
    interaction: discord.Interaction,
    max_retries: int = 3,
    retry_delay: float = 0.35,
    **kwargs,
) -> Optional[discord.WebhookMessage]:
    """Safely send followup message with retry on transient proxy errors."""
    kwargs.setdefault("allowed_mentions", discord.AllowedMentions.none())
    for attempt in range(1, max_retries + 1):
        try:
            return await interaction.followup.send(**kwargs)
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            logger.warning(
                "Transient network/proxy error during followup send (attempt %d/%d): %s",
                attempt, max_retries, err,
            )
            if attempt < max_retries:
                await asyncio.sleep(retry_delay)
            else:
                logger.error("Exhausted retries sending followup for interaction %s: %s", interaction.id, err)
                raise
    return None


async def symbol_autocomplete_handler(interaction: discord.Interaction, current: str) -> List[app_commands.Choice[str]]:
    """Provide real-time hybrid symbol search suggestions for slash commands.

    Combines instant local ranked catalog (500+ presets), live Binance WebSocket symbols,
    and a fast Yahoo Finance Search fallback for any global stock/ETF/index ticker.
    """
    yahoo_feed = None
    live_crypto_symbols = None

    client = getattr(interaction, "client", None)
    engine = getattr(client, "engine", None) if client is not None else None
    feed = getattr(engine, "feed", None) if engine is not None else None
    if feed is not None:
        yahoo_feed = getattr(feed, "yahoo", None)
        price_cache = getattr(feed, "price_cache", None)
        if isinstance(price_cache, dict) and price_cache:
            live_crypto_symbols = list(price_cache.keys())

    suggestions = await get_symbol_autocomplete_async(
        current,
        yahoo_feed=yahoo_feed,
        live_crypto_symbols=live_crypto_symbols,
        lang=interaction_language(interaction),
    )
    return [app_commands.Choice(name=label[:100], value=val[:100]) for label, val in suggestions[:25]]


class RearmAlertModal(discord.ui.Modal):
    """Interactive modal allowing the user to set a new target price or percent on rearm."""

    def __init__(self, engine: AutonomousAlertEngine, alert: AlertRecord, lang: str = LEGACY_LANGUAGE):
        super().__init__(title=t(lang, "modal_title"))
        self.engine = engine
        self.alert = alert
        self.lang = lang
        self.target_price = discord.ui.TextInput(
            label=t(lang, "modal_target"),
            placeholder=t(lang, "modal_target_hint"),
            default=f"{alert.target_price:g}"[:30],
            required=True,
            max_length=30,
        )
        self.note = discord.ui.TextInput(
            label=t(lang, "modal_note"),
            placeholder=t(lang, "modal_note_hint"),
            default=str(alert.note)[:MAX_ALERT_NOTE_LENGTH] if alert.note else None,
            required=False,
            max_length=150,
            style=discord.TextStyle.short,
        )
        self.add_item(self.target_price)
        self.add_item(self.note)

    async def on_submit(self, interaction: discord.Interaction):
        await safe_defer(interaction, ephemeral=True)
        success, msg, new_record = await self.engine.create_user_alert(
            user_id=str(interaction.user.id),
            user_name=interaction.user.name,
            channel_id=str(interaction.channel_id),
            guild_id=str(interaction.guild_id) if interaction.guild else None,
            raw_symbol=self.alert.symbol,
            target_price=self.target_price.value.strip(),
            note=self.note.value.strip() or None,
            notify_dm=self.alert.notify_dm,
            lang=self.lang,
        )
        if success and new_record:
            await safe_followup_send(
                interaction,
                content=t(
                    self.lang,
                    "rearm_done",
                    symbol=new_record.symbol,
                    target=format_price(new_record.target_price, self.lang),
                    direction=new_record.direction,
                    id=new_record.id,
                ),
                ephemeral=True,
            )
        else:
            await safe_followup_send(interaction, content=t(self.lang, "rearm_failed", reason=msg), ephemeral=True)


class AlertDeleteDropdown(discord.ui.Select):
    """Dropdown menu to select and delete an alert with a single click."""

    def __init__(
        self,
        engine: AutonomousAlertEngine,
        alerts: List[AlertRecord],
        user_id: str,
        lang: str = LEGACY_LANGUAGE,
    ):
        self.engine = engine
        self.user_id = user_id

        options = []
        for a in alerts[:25]:  # Discord select menu max is 25 items
            options.append(
                discord.SelectOption(
                    label=_truncate_text(f"ID #{a.id} • {a.symbol} ({format_price(a.target_price, lang)})", 100),
                    value=str(a.id)[:100],
                    description=_truncate_text(f"{a.direction} | " + t(lang, "dropdown_initial", price=format_price(a.initial_price, lang)), 100),
                    emoji="🗑",
                )
            )

        super().__init__(
            placeholder=t(lang, "dropdown_placeholder"),
            min_values=1,
            max_values=1,
            options=options,
            custom_id="select_delete_alert",
        )

    async def callback(self, interaction: discord.Interaction):
        lang = interaction_language(interaction)
        if str(interaction.user.id) != self.user_id:
            await interaction.response.send_message(t(lang, "dropdown_not_yours"), ephemeral=True)
            return

        alert_id = int(self.values[0])
        success = await self.engine.db.cancel_alert(alert_id=alert_id, user_id=self.user_id)
        if success:
            self.disabled = True
            await interaction.response.edit_message(view=self.view)
            await safe_followup_send(interaction, content=t(lang, "dropdown_done", id=alert_id), ephemeral=True)
        else:
            await interaction.response.send_message(t(lang, "dropdown_failed"), ephemeral=True)


class AlertListView(discord.ui.View):
    """View container for /alert list with delete dropdown."""

    def __init__(
        self,
        engine: AutonomousAlertEngine,
        alerts: List[AlertRecord],
        user_id: str,
        lang: str = LEGACY_LANGUAGE,
    ):
        super().__init__(timeout=120)
        active_alerts = [a for a in alerts if a.status == "ACTIVE"]
        if active_alerts:
            self.add_item(AlertDeleteDropdown(engine, active_alerts, user_id, lang))


class RearmAlertButton(
    discord.ui.DynamicItem[discord.ui.Button],
    template=r"btn_rearm:(?P<id>[0-9]+)",
):
    """Stateless persistent button that resolves AlertRecord from SQLite across bot restarts."""

    def __init__(self, alert_id: int, lang: str = LEGACY_LANGUAGE) -> None:
        self.alert_id = alert_id
        super().__init__(
            discord.ui.Button(
                label=t(lang, "button_rearm"),
                style=discord.ButtonStyle.green,
                custom_id=f"btn_rearm:{alert_id}",
            )
        )

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Button,
        match: re.Match[str],
    ) -> "RearmAlertButton":
        return cls(int(match["id"]), interaction_language(interaction))

    async def callback(self, interaction: discord.Interaction) -> None:
        lang = interaction_language(interaction)
        view = self.view
        engine: Optional[AutonomousAlertEngine] = getattr(view, "engine", None) or getattr(
            interaction.client, "engine", None
        )
        alert: Optional[AlertRecord] = getattr(view, "alert", None)
        if alert is None and engine is not None:
            alert = await engine.db.get_alert_by_id(self.alert_id)
        if engine is None or alert is None:
            await interaction.response.send_message(
                t(lang, "button_alert_missing"),
                ephemeral=True,
            )
            return
        if str(interaction.user.id) != str(alert.user_id):
            await interaction.response.send_message(
                t(lang, "button_not_owner"),
                ephemeral=True,
            )
            return
        await interaction.response.send_modal(RearmAlertModal(engine, alert, lang))


class DismissAlertButton(
    discord.ui.DynamicItem[discord.ui.Button],
    template=r"btn_dismiss:(?P<id>[0-9]+)",
):
    """Stateless persistent dismiss button working even after bot restarts."""

    def __init__(self, alert_id: int, lang: str = LEGACY_LANGUAGE) -> None:
        self.alert_id = alert_id
        super().__init__(
            discord.ui.Button(
                label=t(lang, "button_dismiss"),
                style=discord.ButtonStyle.secondary,
                custom_id=f"btn_dismiss:{alert_id}",
            )
        )

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Button,
        match: re.Match[str],
    ) -> "DismissAlertButton":
        return cls(int(match["id"]), interaction_language(interaction))

    async def callback(self, interaction: discord.Interaction) -> None:
        lang = interaction_language(interaction)
        view = self.view
        engine: Optional[AutonomousAlertEngine] = getattr(view, "engine", None) or getattr(
            interaction.client, "engine", None
        )
        alert: Optional[AlertRecord] = getattr(view, "alert", None)
        if alert is None and engine is not None:
            alert = await engine.db.get_alert_by_id(self.alert_id)
        if alert is not None and str(interaction.user.id) != str(alert.user_id):
            await interaction.response.send_message(
                t(lang, "button_not_owner"),
                ephemeral=True,
            )
            return

        if view is not None:
            for child in view.children:
                if hasattr(child, "disabled"):
                    child.disabled = True
            await interaction.response.edit_message(view=view)
            view.stop()
        else:
            disabled_view = discord.ui.View(timeout=0)
            disabled_view.add_item(
                discord.ui.Button(
                    label=t(lang, "button_rearm"),
                    style=discord.ButtonStyle.green,
                    custom_id=f"btn_rearm:{self.alert_id}",
                    disabled=True,
                )
            )
            disabled_view.add_item(
                discord.ui.Button(
                    label=t(lang, "button_dismiss"),
                    style=discord.ButtonStyle.secondary,
                    custom_id=f"btn_dismiss:{self.alert_id}",
                    disabled=True,
                )
            )
            await interaction.response.edit_message(view=disabled_view)


class AlertActionView(discord.ui.View):
    """Interactive Discord buttons attached to triggered alert messages."""

    def __init__(self, engine: AutonomousAlertEngine, alert: AlertRecord, lang: str = LEGACY_LANGUAGE):
        super().__init__(timeout=3600)
        self.engine = engine
        self.alert = alert
        self.rearm_button = RearmAlertButton(alert.id, lang)
        self.dismiss_button = DismissAlertButton(alert.id, lang)
        self.add_item(self.rearm_button)
        self.add_item(self.dismiss_button)


# category -> (color, emoji, has a description, [(field name, field value key)]).
# A field name is either a translation key or a literal command name.
_HELP_CATEGORIES = {
    "overview": (0x00D26A, "🚀", True, [("help_overview_name", "help_overview_value")]),
    "alerts": (0x3399FF, "🎯", True, [
        ("🟢 /alert set", "help_alerts_set"),
        ("📋 /alert list", "help_alerts_list"),
        ("🗑 /alert clear", "help_alerts_clear"),
        ("❌ /alert delete", "help_alerts_delete"),
    ]),
    "market": (0xF1C40F, "💰", False, [
        ("🔍 /price", "help_market_price"),
        ("⭐ /watchlist show", "help_market_show"),
        ("➕ /watchlist add & remove", "help_market_edit"),
    ]),
    "symbols": (0x9B59B6, "📊", True, [
        ("help_symbols_crypto", "help_symbols_crypto_value"),
        ("help_symbols_stocks", "help_symbols_stocks_value"),
        ("help_symbols_bist", "help_symbols_bist_value"),
        ("help_symbols_other", "help_symbols_other_value"),
    ]),
    "tradingview": (0x1E88E5, "🔔", True, [
        ("help_tradingview_url", "help_tradingview_url_value"),
        ("help_tradingview_json", "help_tradingview_json_value"),
        ("help_tradingview_text", "help_tradingview_text_value"),
    ]),
}


def build_help_embed(category: str, lang: str) -> discord.Embed:
    """Build the /help page of one category."""
    color, _, has_description, fields = _HELP_CATEGORIES[category]
    embed = discord.Embed(
        title=t(lang, f"help_{category}_title"),
        description=t(lang, f"help_{category}_description") if has_description else None,
        color=color,
    )
    for name, value_key in fields:
        embed.add_field(name=t(lang, name) if name.startswith("help_") else name, value=t(lang, value_key), inline=False)
    embed.set_footer(text=t(lang, "help_category_footer"))
    return embed


class HelpCategorySelect(discord.ui.Select):
    """Interactive help dropdown switching between topic embeds."""

    def __init__(self, lang: str = LEGACY_LANGUAGE):
        self.lang = lang
        options = [
            discord.SelectOption(label=t(lang, f"help_option_{category}"), value=category, emoji=emoji)
            for category, (_, emoji, _, _) in _HELP_CATEGORIES.items()
        ]
        super().__init__(placeholder=t(lang, "help_placeholder"), min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.edit_message(embed=build_help_embed(self.values[0], self.lang), view=self.view)


class HelpView(discord.ui.View):
    """View containing the help category dropdown."""

    def __init__(self, lang: str = LEGACY_LANGUAGE):
        super().__init__(timeout=180)
        self.add_item(HelpCategorySelect(lang))


_commands_synced_globally: bool = False


_UNSET = object()


class DiscordAlertBot(commands.Bot):
    """Discord Bot implementation handling Slash Commands, Autocomplete, Watchlist, and Notifications."""

    def __init__(
        self,
        engine: AutonomousAlertEngine,
        settings: Settings,
        proxy_override: object = _UNSET,
    ):
        intents = discord.Intents.default()
        if proxy_override is _UNSET:
            proxy_list = getattr(settings, "discord_proxy_list", None)
            if proxy_list:
                proxy_url = proxy_list[0]
            else:
                proxy_url = (settings.DISCORD_PROXY or "").strip() or None
        else:
            proxy_url = (str(proxy_override).strip() or None) if proxy_override is not None else None
        super().__init__(
            command_prefix="!",
            intents=intents,
            proxy=proxy_url,
            allowed_mentions=discord.AllowedMentions.none(),
        )
        self.engine = engine
        self.settings = settings
        self.active_proxy = proxy_url
        self.start_time = time.time()
        self._watchlist_lock: Optional[asyncio.Lock] = None
        self._watchlist_lock_loop: Optional[asyncio.AbstractEventLoop] = None
        self.engine.trigger_callback = self.dispatch_alert_notification
        logging.getLogger("discord.gateway").setLevel(logging.INFO)
        logging.getLogger("discord.client").setLevel(logging.INFO)
        if proxy_url:
            logger.info("Discord Bot configured with outbound proxy: %s", proxy_url)
        elif proxy_override is None and getattr(settings, "discord_proxy_list", []):
            logger.info("Discord Bot attempting direct connection (proxy fallback mode).")

    def _get_watchlist_lock(self) -> asyncio.Lock:
        """Return an asyncio.Lock bound to the active event loop for atomic watchlist quota enforcement."""
        loop = asyncio.get_running_loop()
        if self._watchlist_lock is None or self._watchlist_lock_loop is not loop:
            self._watchlist_lock = asyncio.Lock()
            self._watchlist_lock_loop = loop
        return self._watchlist_lock

    async def setup_hook(self) -> None:
        """Register persistent dynamic items, slash command groups, and sync tree."""
        global _commands_synced_globally
        self.add_dynamic_items(RearmAlertButton, DismissAlertButton)
        self._register_commands()
        self._setup_error_handler()
        if forced_language(self.settings) is None:
            await self.tree.set_translator(CommandTranslator())
        if not _commands_synced_globally:
            try:
                synced = await self.tree.sync()
                _commands_synced_globally = True
                logger.info("Synced %d Discord Slash Commands.", len(synced))
            except Exception as e:
                logger.warning("Failed syncing slash command tree: %s", e)
        else:
            logger.info("Slash commands already synced globally in this session; skipping remote tree sync.")

    def _setup_error_handler(self) -> None:
        """Global error handler for slash commands."""
        @self.tree.error
        async def on_app_command_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
            safe_error = _redact_sensitive_text(error, max_length=1000)
            logger.error(
                "Error executing command %s: %s",
                interaction.command.name if interaction.command else "unknown",
                safe_error,
                exc_info=(safe_error == " ".join(str(error).splitlines()).strip()),
            )
            lang = interaction_language(interaction)
            err_str = str(error)
            is_proxy_err = "503" in err_str or "ClientHttpProxyError" in err_str or "Proxy" in err_str or "Cannot connect to host" in err_str

            if is_proxy_err:
                proxy_label = _redact_sensitive_text(self.active_proxy) if self.active_proxy else "proxy"
                msg = t(lang, "error_proxy", proxy=proxy_label)
            else:
                msg = t(lang, "error_unexpected")

            msg = _truncate_text(_sanitize_mentions(msg), MAX_DISCORD_CONTENT_LENGTH)

            try:
                if interaction.response.is_done():
                    await interaction.followup.send(msg, ephemeral=True, allowed_mentions=discord.AllowedMentions.none())
                else:
                    await interaction.response.send_message(msg, ephemeral=True, allowed_mentions=discord.AllowedMentions.none())
            except Exception as send_err:
                logger.debug("Could not deliver error message to Discord user: %s", _redact_sensitive_text(send_err))

    async def on_connect(self) -> None:
        """Invoked when bot establishes connection with Discord Gateway."""
        latency_str = f"{self.latency * 1000:.1f}ms" if self.latency and self.latency > 0 else "N/A"
        logger.info("🔌 Discord Gateway connected (Latency: %s). Waiting for READY event...", latency_str)

    async def on_ready(self) -> None:
        """Invoked when bot successfully logs into Discord Gateway and goes Online."""
        logger.info("🚀 Discord Bot is ONLINE! Logged in as: %s (ID: %s)", self.user, self.user.id if self.user else "N/A")
        try:
            await self.change_presence(
                activity=discord.Activity(
                    type=discord.ActivityType.watching,
                    name=t(server_language(self.settings), "presence"),
                ),
                status=discord.Status.online,
            )
        except Exception as e:
            logger.debug("Failed updating presence activity: %s", e)

    async def on_resumed(self) -> None:
        """Invoked when bot resumes a disconnected session with Discord Gateway."""
        logger.info("♻️ Discord Gateway session RESUMED. Resuming normal operations.")

    async def on_disconnect(self) -> None:
        """Invoked when bot loses connection to Discord Gateway."""
        logger.warning("⚡ Discord Gateway DISCONNECTED! Awaiting automatic reconnection or supervisor restart.")

    async def on_error(self, event_method: str, *args, **kwargs) -> None:
        """Catch-all for unhandled exceptions in event listeners."""
        logger.error("❌ Unhandled exception in Discord event '%s'", event_method, exc_info=True)

    def _register_commands(self) -> None:
        """Define all slash commands and command groups."""
        # Discord shows these English defaults unless CommandTranslator supplies the user's language
        base_lang = forced_language(self.settings) or ENGLISH

        def text(key: str) -> app_commands.locale_str:
            return app_commands.locale_str(t(base_lang, key), key=key)

        alert_group = app_commands.Group(name="alert", description=text("cmd_alert"))
        watchlist_group = app_commands.Group(name="watchlist", description=text("cmd_watchlist"))

        # --- /alert set ---
        @alert_group.command(name="set", description=text("cmd_set"))
        @app_commands.describe(
            symbol=text("cmd_set_symbol"),
            target_price=text("cmd_set_target"),
            note=text("cmd_set_note"),
            dm=text("cmd_set_dm"),
        )
        @app_commands.autocomplete(symbol=symbol_autocomplete_handler)
        async def set_alert(
            interaction: discord.Interaction,
            symbol: app_commands.Range[str, 1, 64],
            target_price: app_commands.Range[str, 1, 64],
            note: Optional[app_commands.Range[str, 1, 150]] = None,
            dm: Optional[bool] = False,
        ):
            await safe_defer(interaction, ephemeral=False)
            bounded_symbol = str(symbol).strip()[:MAX_SYMBOL_INPUT_LENGTH]
            lang = interaction_language(interaction)
            bounded_target = str(target_price).strip()[:MAX_SYMBOL_INPUT_LENGTH]
            bounded_note = note.strip()[:MAX_ALERT_NOTE_LENGTH] if isinstance(note, str) and note.strip() else None

            success, msg, record = await self.engine.create_user_alert(
                user_id=str(interaction.user.id),
                user_name=interaction.user.name,
                channel_id=str(interaction.channel_id),
                guild_id=str(interaction.guild_id) if interaction.guild else None,
                raw_symbol=bounded_symbol,
                target_price=bounded_target,
                note=bounded_note,
                notify_dm=bool(dm),
                lang=lang,
            )

            if not success or not record:
                safe_msg = _truncate_text(_sanitize_mentions(msg), MAX_DISCORD_CONTENT_LENGTH - 4)
                await safe_followup_send(
                    interaction,
                    content=f"❌ {safe_msg}",
                    allowed_mentions=discord.AllowedMentions.none(),
                )
                return

            direction_label = "🟢 " + t(lang, "direction_above") if record.direction == "ABOVE" else "🔴 " + t(lang, "direction_below")
            dm_badge = t(lang, "set_dm_badge") if record.notify_dm else ""
            if record.initial_price > 0 and math.isfinite(record.initial_price):
                pct_distance = ((record.target_price - record.initial_price) / record.initial_price) * 100
                target_field_val = f"`{format_price(record.target_price, lang)}` (`{pct_distance:+.2f}%`)"
            else:
                target_field_val = f"`{format_price(record.target_price, lang)}`"

            embed = discord.Embed(
                title=_truncate_text(t(lang, "set_title", symbol=record.symbol), MAX_EMBED_TITLE_LENGTH),
                color=0x00FF88 if record.direction == "ABOVE" else 0xFF3366,
                timestamp=datetime.fromisoformat(record.created_at),
            )
            embed.add_field(name=t(lang, "set_current_price"), value=f"`{format_price(record.initial_price, lang)}`", inline=True)
            embed.add_field(
                name=t(lang, "target_price"),
                value=_truncate_text(target_field_val, MAX_EMBED_FIELD_VALUE_LENGTH),
                inline=True,
            )
            embed.add_field(name=t(lang, "set_direction"), value=f"`{direction_label}`", inline=False)
            if record.note:
                embed.add_field(
                    name=t(lang, "set_note"),
                    value=_truncate_text(f"> {record.note}", MAX_EMBED_FIELD_VALUE_LENGTH),
                    inline=False,
                )
            embed.set_footer(text=t(lang, "set_footer", id=record.id, asset_type=record.asset_type, dm_badge=dm_badge))

            await safe_followup_send(
                interaction,
                content=f"{interaction.user.mention}",
                embed=embed,
                allowed_mentions=discord.AllowedMentions(everyone=False, roles=False, users=[interaction.user]),
            )

        # --- /alert list ---
        @alert_group.command(name="list", description=text("cmd_list"))
        @app_commands.describe(status=text("cmd_list_status"))
        @app_commands.choices(status=[
            app_commands.Choice(name=text("choice_list_active"), value="ACTIVE"),
            app_commands.Choice(name=text("choice_list_triggered"), value="TRIGGERED"),
            app_commands.Choice(name=text("choice_list_all"), value="ALL"),
        ])
        async def list_alerts(interaction: discord.Interaction, status: Optional[str] = "ACTIVE"):
            await safe_defer(interaction, ephemeral=True)
            lang = interaction_language(interaction)
            filter_status = None if status == "ALL" else status
            alerts = await self.engine.db.get_user_alerts(user_id=str(interaction.user.id), status=filter_status)

            if not alerts:
                await safe_followup_send(interaction, content=t(lang, "list_empty"), ephemeral=True)
                return

            embed = discord.Embed(
                title=t(lang, "list_title", count=len(alerts)),
                color=0x3399FF,
            )

            displayed_alerts = alerts[:15]
            active_symbols = list(dict.fromkeys(a.symbol for a in displayed_alerts if a.status == "ACTIVE"))
            prices_by_symbol = {}
            if active_symbols:
                semaphore = asyncio.Semaphore(WATCHLIST_FETCH_CONCURRENCY)

                async def _fetch_alert_price(sym: str) -> Optional[float]:
                    async with semaphore:
                        return await self.engine.feed.get_current_price(sym)

                price_results = await asyncio.gather(
                    *[_fetch_alert_price(sym) for sym in active_symbols],
                    return_exceptions=True,
                )
                for sym, res in zip(active_symbols, price_results):
                    prices_by_symbol[sym] = None if isinstance(res, Exception) else res

            for a in displayed_alerts:
                status_icon = "🟢" if a.status == "ACTIVE" else ("⚡" if a.status == "TRIGGERED" else "⚪")
                arrow = "⬆️" if a.direction == "ABOVE" else "⬇️"
                note_str = f"\n> 📝 *{a.note}*" if a.note else ""
                dm_str = " 📬" if a.notify_dm else ""
                initial_str = t(lang, "list_initial", price=format_price(a.initial_price, lang))

                current_price = prices_by_symbol.get(a.symbol) if a.status == "ACTIVE" else None
                if current_price is not None and math.isfinite(current_price) and current_price > 0 and a.status == "ACTIVE":
                    pct_distance = ((a.target_price - current_price) / current_price) * 100
                    dist_str = t(lang, "list_distance", distance=f"{pct_distance:+.2f}")
                    price_line = t(lang, "list_now", price=format_price(current_price, lang)) + dist_str + " | " + initial_str
                else:
                    price_line = initial_str

                embed.add_field(
                    name=_truncate_text(
                        f"{status_icon} ID `#{a.id}`: {a.symbol} {arrow} `{format_price(a.target_price, lang)}`{dm_str}",
                        MAX_EMBED_FIELD_NAME_LENGTH,
                    ),
                    value=_truncate_text(
                        t(lang, "list_status", status=a.status) + f" | {price_line}{note_str}",
                        MAX_EMBED_FIELD_VALUE_LENGTH,
                    ),
                    inline=False,
                )

            if len(alerts) > 15:
                embed.set_footer(text=t(lang, "list_footer", count=len(alerts)))

            view = AlertListView(self.engine, alerts, str(interaction.user.id), lang)
            await safe_followup_send(interaction, embed=embed, view=view, ephemeral=True)

        # --- /alert clear ---
        @alert_group.command(name="clear", description=text("cmd_clear"))
        @app_commands.describe(scope=text("cmd_clear_scope"))
        @app_commands.choices(scope=[
            app_commands.Choice(name=text("choice_clear_triggered"), value="TRIGGERED"),
            app_commands.Choice(name=text("choice_clear_active"), value="ACTIVE"),
            app_commands.Choice(name=text("choice_clear_all"), value="ALL"),
        ])
        async def clear_alerts(interaction: discord.Interaction, scope: Optional[str] = "TRIGGERED"):
            await safe_defer(interaction, ephemeral=True)
            lang = interaction_language(interaction)
            deleted_count = await self.engine.db.clear_user_alerts(user_id=str(interaction.user.id), status=scope)
            if deleted_count > 0:
                done_key = {"TRIGGERED": "clear_done_triggered", "ACTIVE": "clear_done_active"}.get(scope, "clear_done_all")
                await safe_followup_send(interaction, content=t(lang, done_key, count=deleted_count), ephemeral=True)
            else:
                await safe_followup_send(interaction, content=t(lang, "clear_none"), ephemeral=True)

        # --- /alert delete ---
        @alert_group.command(name="delete", description=text("cmd_delete"))
        @app_commands.describe(alert_id=text("cmd_delete_id"))
        async def delete_alert(interaction: discord.Interaction, alert_id: int):
            await safe_defer(interaction, ephemeral=True)
            lang = interaction_language(interaction)
            success = await self.engine.db.cancel_alert(alert_id=alert_id, user_id=str(interaction.user.id))
            if success:
                await safe_followup_send(interaction, content=t(lang, "delete_done", id=alert_id), ephemeral=True)
            else:
                await safe_followup_send(interaction, content=t(lang, "delete_not_found", id=alert_id), ephemeral=True)

        # --- /price ---
        @self.tree.command(name="price", description=text("cmd_price"))
        @app_commands.describe(symbol=text("cmd_price_symbol"))
        @app_commands.autocomplete(symbol=symbol_autocomplete_handler)
        async def price_query(interaction: discord.Interaction, symbol: app_commands.Range[str, 1, 64]):
            await safe_defer(interaction, ephemeral=False)
            bounded_symbol = str(symbol).strip()[:MAX_SYMBOL_INPUT_LENGTH]
            lang = interaction_language(interaction)
            norm_symbol, _ = classify_and_normalize(bounded_symbol)
            current_price = await self.engine.feed.get_current_price(bounded_symbol)
            if current_price is None:
                safe_sym = _sanitize_mentions(bounded_symbol)
                content = _truncate_text(t(lang, "price_failed", symbol=safe_sym), MAX_DISCORD_CONTENT_LENGTH)
                await safe_followup_send(
                    interaction,
                    content=content,
                    allowed_mentions=discord.AllowedMentions.none(),
                )
                return

            display_title = bounded_symbol.upper().strip()
            if display_title != norm_symbol:
                display_title = f"{display_title} ({norm_symbol})"

            embed = discord.Embed(
                title=_truncate_text(t(lang, "price_title", symbol=display_title), MAX_EMBED_TITLE_LENGTH),
                color=0x3399FF,
                timestamp=datetime.now(),
            )
            embed.add_field(name=t(lang, "price_value"), value=f"`{format_price(current_price, lang)}`", inline=True)
            await safe_followup_send(interaction, embed=embed)

        # --- /watchlist show ---
        @watchlist_group.command(name="show", description=text("cmd_watchlist_show"))
        async def watchlist_show(interaction: discord.Interaction):
            await safe_defer(interaction, ephemeral=False)
            lang = interaction_language(interaction)
            symbols = await self.engine.db.get_user_watchlist(str(interaction.user.id))

            if not symbols:
                await safe_followup_send(
                    interaction,
                    content=t(lang, "watchlist_empty"),
                    ephemeral=True,
                )
                return

            embed = discord.Embed(
                title=t(lang, "watchlist_title"),
                description=t(lang, "watchlist_description"),
                color=0xF1C40F,
                timestamp=datetime.now(),
            )

            displayed_symbols = symbols[:MAX_WATCHLIST_ITEMS]
            semaphore = asyncio.Semaphore(WATCHLIST_FETCH_CONCURRENCY)

            async def _fetch_one(sym: str) -> Optional[float]:
                async with semaphore:
                    return await self.engine.feed.get_current_price(sym)

            results = await asyncio.gather(
                *[_fetch_one(sym) for sym in displayed_symbols],
                return_exceptions=True,
            )

            for sym, res in zip(displayed_symbols, results):
                price = None if isinstance(res, Exception) else res
                embed.add_field(name=f"🔹 {sym}", value=f"`{format_price(price, lang)}`", inline=True)

            if len(symbols) > MAX_WATCHLIST_ITEMS:
                embed.set_footer(
                    text=t(lang, "watchlist_footer_truncated", shown=MAX_WATCHLIST_ITEMS, count=len(symbols))
                )
            else:
                embed.set_footer(text=t(lang, "watchlist_footer", count=len(symbols)))
            await safe_followup_send(interaction, embed=embed)

        # --- /watchlist add ---
        @watchlist_group.command(name="add", description=text("cmd_watchlist_add"))
        @app_commands.describe(symbol=text("cmd_watchlist_add_symbol"))
        @app_commands.autocomplete(symbol=symbol_autocomplete_handler)
        async def watchlist_add(interaction: discord.Interaction, symbol: str):
            await safe_defer(interaction, ephemeral=True)
            lang = interaction_language(interaction)
            norm_symbol, asset_type = classify_and_normalize(symbol)
            if not is_valid_yahoo_symbol(norm_symbol):
                await safe_followup_send(
                    interaction,
                    content=t(lang, "watchlist_invalid"),
                    ephemeral=True,
                )
                return

            user_id_str = str(interaction.user.id)
            async with self._get_watchlist_lock():
                existing = await self.engine.db.get_user_watchlist(user_id_str)
                if norm_symbol in existing:
                    already_exists = True
                    quota_reached = False
                    success = False
                elif len(existing) >= MAX_WATCHLIST_ITEMS:
                    already_exists = False
                    quota_reached = True
                    success = False
                else:
                    already_exists = False
                    quota_reached = False
                    success = await self.engine.db.add_to_watchlist(user_id_str, norm_symbol, asset_type)

            if already_exists:
                await safe_followup_send(
                    interaction,
                    content=t(lang, "watchlist_exists", symbol=norm_symbol),
                    ephemeral=True,
                )
                return
            if quota_reached:
                await safe_followup_send(
                    interaction,
                    content=t(lang, "watchlist_full", limit=MAX_WATCHLIST_ITEMS),
                    ephemeral=True,
                )
                return

            if success:
                price = await self.engine.feed.get_current_price(norm_symbol)
                price_info = t(lang, "watchlist_added_price", price=format_price(price, lang)) if price is not None else ""
                await safe_followup_send(
                    interaction,
                    content=t(lang, "watchlist_added", symbol=norm_symbol, price=price_info),
                    ephemeral=True,
                )
            else:
                await safe_followup_send(
                    interaction,
                    content=t(lang, "watchlist_exists", symbol=norm_symbol),
                    ephemeral=True,
                )

        # --- /watchlist remove ---
        @watchlist_group.command(name="remove", description=text("cmd_watchlist_remove"))
        @app_commands.describe(symbol=text("cmd_watchlist_remove_symbol"))
        @app_commands.autocomplete(symbol=symbol_autocomplete_handler)
        async def watchlist_remove(interaction: discord.Interaction, symbol: str):
            await safe_defer(interaction, ephemeral=True)
            lang = interaction_language(interaction)
            norm_symbol, _ = classify_and_normalize(symbol)
            success = await self.engine.db.remove_from_watchlist(str(interaction.user.id), norm_symbol)

            if success:
                await safe_followup_send(interaction, content=t(lang, "watchlist_removed", symbol=norm_symbol), ephemeral=True)
            else:
                await safe_followup_send(interaction, content=t(lang, "watchlist_not_found", symbol=norm_symbol), ephemeral=True)

        # --- /help ---
        @self.tree.command(name="help", description=text("cmd_help"))
        async def help_command(interaction: discord.Interaction):
            await safe_defer(interaction, ephemeral=True)
            lang = interaction_language(interaction)
            embed = discord.Embed(
                title=t(lang, "help_title"),
                description=t(lang, "help_description"),
                color=0x00D26A,
            )
            embed.set_footer(text=t(lang, "help_footer"))
            view = HelpView(lang)
            await safe_followup_send(interaction, embed=embed, view=view, ephemeral=True)

        # --- /stats ---
        @self.tree.command(name="stats", description=text("cmd_stats"))
        async def stats_command(interaction: discord.Interaction):
            await safe_defer(interaction, ephemeral=False)
            lang = interaction_language(interaction)
            db_stats = await self.engine.db.get_database_stats()
            uptime_seconds = int(time.time() - self.start_time)
            uptime_hours, rem = divmod(uptime_seconds, 3600)
            uptime_mins, uptime_secs = divmod(rem, 60)

            raw_latency = self.latency
            latency_ms = (
                round(raw_latency * 1000, 1)
                if (
                    isinstance(raw_latency, (int, float))
                    and not isinstance(raw_latency, bool)
                    and math.isfinite(raw_latency)
                    and raw_latency >= 0
                )
                else 0.0
            )

            embed = discord.Embed(
                title=t(lang, "stats_title"),
                color=0x3399FF,
                timestamp=datetime.now(),
            )
            embed.add_field(name=t(lang, "stats_ping"), value=f"`{latency_ms} ms`", inline=True)
            embed.add_field(
                name=t(lang, "stats_uptime"),
                value=t(lang, "stats_uptime_value", hours=uptime_hours, minutes=uptime_mins, seconds=uptime_secs),
                inline=True,
            )
            embed.add_field(name=t(lang, "stats_active"), value=t(lang, "stats_count", count=db_stats["active_alerts"]), inline=True)
            embed.add_field(name=t(lang, "stats_triggered"), value=t(lang, "stats_count", count=db_stats["triggered_alerts"]), inline=True)
            embed.add_field(name=t(lang, "stats_watchlist"), value=t(lang, "stats_count", count=db_stats["watchlist_items"]), inline=True)
            embed.add_field(name=t(lang, "stats_feed"), value="`Binance WS + Yahoo Poller`", inline=True)
            embed.set_footer(text="Market Alert Engine")

            await safe_followup_send(interaction, embed=embed)

        self.tree.add_command(alert_group)
        self.tree.add_command(watchlist_group)

    async def dispatch_alert_notification(self, alert: AlertRecord, current_price: float) -> bool:
        """Send rich embed notification to target channel or directly via DM. Returns True if delivered, False otherwise."""
        if self.is_closed() or not self.is_ready():
            logger.warning("Discord Alert Bot client is closed or not ready. Skipping dispatch for alert #%d.", alert.id)
            return False

        is_bullish = alert.direction == "ABOVE"
        lang = alert_language(alert, self.settings)
        direction_label = t(lang, "direction_above" if is_bullish else "direction_below")
        color = 0x00FF88 if is_bullish else 0xFF3366
        icon = "🚀" if is_bullish else "⚠️"
        if alert.initial_price > 0 and math.isfinite(alert.initial_price):
            pct_change = ((current_price - alert.initial_price) / alert.initial_price) * 100
            pct_suffix = f" (`{pct_change:+.2f}%`)"
        else:
            pct_suffix = ""

        embed = discord.Embed(
            title=_truncate_text(t(lang, "trigger_title", icon=icon, symbol=alert.symbol), MAX_EMBED_TITLE_LENGTH),
            description=_truncate_text(t(lang, "trigger_description", symbol=alert.symbol, change=pct_suffix), MAX_EMBED_DESCRIPTION_LENGTH),
            color=color,
            timestamp=datetime.now(),
        )
        embed.add_field(name=t(lang, "target_price"), value=f"`{format_price(alert.target_price, lang)}`", inline=True)
        embed.add_field(name=t(lang, "trigger_price"), value=f"`{format_price(current_price, lang)}`", inline=True)
        embed.add_field(name=t(lang, "trigger_initial"), value=f"`{format_price(alert.initial_price, lang)}`", inline=True)
        embed.add_field(name=t(lang, "trigger_direction"), value=f"`{direction_label}`", inline=False)

        if alert.note:
            embed.add_field(
                name=t(lang, "trigger_note"),
                value=_truncate_text(f"> {alert.note}", MAX_EMBED_FIELD_VALUE_LENGTH),
                inline=False,
            )

        embed.set_footer(text=t(lang, "trigger_footer", id=alert.id))
        view = AlertActionView(self.engine, alert, lang)
        content = f"<@{alert.user_id}>"

        # 1. If notify_dm is requested, attempt Direct Message dispatch first
        if alert.notify_dm:
            for attempt in range(1, 4):
                try:
                    user = self.get_user(int(alert.user_id)) or await self.fetch_user(int(alert.user_id))
                    if user:
                        await user.send(content=t(lang, "trigger_dm"), embed=embed, view=view)
                        logger.info("Successfully dispatched DM alert #%d to user %s", alert.id, alert.user_id)
                        return True
                except (aiohttp.ClientError, asyncio.TimeoutError) as dm_net_err:
                    if attempt < 3:
                        await asyncio.sleep(0.5)
                    else:
                        logger.warning("Failed sending DM to user %s after 3 attempts: %s", alert.user_id, dm_net_err)
                except Exception as dm_err:
                    logger.warning("Failed sending DM to user %s (falling back to channel): %s", alert.user_id, dm_err)
                    break

        # 2. Standard Channel dispatch
        target_channel_id = self.settings.DISCORD_ALERT_CHANNEL_ID or int(alert.channel_id)

        delivered = False
        owner_mention_policy = discord.AllowedMentions(
            everyone=False,
            roles=False,
            users=[discord.Object(id=int(alert.user_id))],
        )
        for attempt in range(1, 4):
            try:
                channel = self.get_channel(target_channel_id)
                if not channel:
                    channel = await self.fetch_channel(target_channel_id)
                if not channel:
                    logger.error("Could not find Discord channel %s to dispatch alert.", target_channel_id)
                    break
                await channel.send(content=content, embed=embed, view=view, allowed_mentions=owner_mention_policy)
                logger.info("Successfully announced alert #%d in Discord channel %s", alert.id, target_channel_id)
                delivered = True
                break
            except (aiohttp.ClientError, asyncio.TimeoutError) as net_err:
                if attempt < 3:
                    logger.warning("Attempt %d/3 failed sending alert to channel %s: %s. Retrying in 0.5s...", attempt, target_channel_id, net_err)
                    await asyncio.sleep(0.5)
                else:
                    logger.error("Failed to send alert message to Discord channel after 3 attempts: %s", net_err, exc_info=True)
            except Exception as e:
                logger.error("Failed to send alert message to Discord channel: %s", e, exc_info=True)
                break

        return delivered
