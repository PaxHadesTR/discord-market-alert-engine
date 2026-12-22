"""Language support: message completeness, language selection, and bot replies in both languages."""
import re
import string
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import aiosqlite
import discord
import pytest
import pytest_asyncio
from pydantic import ValidationError

from app.bot.client import AlertActionView, DiscordAlertBot, HelpView, build_help_embed
from app.config import Settings
from app.database.db import AlertDatabase
from app.i18n import (
    MESSAGES,
    SUPPORTED_LANGUAGES,
    CommandTranslator,
    alert_language,
    interaction_language,
    server_language,
    t,
)
from app.market_data.symbols import AUTOCOMPLETE_PRESETS, get_symbol_autocomplete, get_symbol_autocomplete_async
from app.market_data.symbol_labels_en import ENGLISH_LABELS
from app.models.alert import AlertPayload
from app.providers.discord import DiscordBotNotificationProvider
from app.services.alert_engine import AutonomousAlertEngine, parse_target_price_input

TURKISH_LETTERS = re.compile("[çğıöşüÇĞİÖŞÜ]")
HELP_CATEGORIES = ("overview", "alerts", "market", "symbols", "tradingview")


def _interaction(locale, bot=None, user_id: int = 111):
    interaction = MagicMock()
    interaction.locale = locale
    interaction.client = bot or SimpleNamespace(settings=Settings(_env_file=None))
    interaction.user.id = user_id
    interaction.user.name = "Trader"
    interaction.user.mention = f"<@{user_id}>"
    interaction.channel_id = 222
    interaction.guild_id = 333
    interaction.response.is_done = MagicMock(return_value=False)
    interaction.response.defer = AsyncMock()
    interaction.response.send_message = AsyncMock()
    interaction.response.send_modal = AsyncMock()
    interaction.response.edit_message = AsyncMock()
    interaction.followup.send = AsyncMock()
    return interaction


def _visible_text(call) -> str:
    """Join every text a user would see in a sent message."""
    kwargs = call.kwargs
    parts = [str(kwargs.get("content") or "")]
    embed = kwargs.get("embed")
    if embed is not None:
        parts += [embed.title or "", embed.description or "", embed.footer.text or ""]
        parts += [f"{f.name} {f.value}" for f in embed.fields]
    view = kwargs.get("view")
    for child in getattr(view, "children", []):
        item = getattr(child, "item", child)
        parts += [str(getattr(item, "label", "") or ""), str(getattr(item, "placeholder", "") or "")]
        parts += [f"{o.label} {o.description or ''}" for o in getattr(item, "options", [])]
    return "\n".join(parts)


@pytest_asyncio.fixture
async def make_bot(tmp_path):
    """Build a bot on a real engine and SQLite file, with market prices mocked at $100."""
    bots = []

    async def _make(**settings_kwargs):
        settings = Settings(_env_file=None, DISCORD_BOT_TOKEN="mock_token", **settings_kwargs)
        db = AlertDatabase(str(tmp_path / f"i18n_{len(bots)}.db"))
        await db.init_db()
        feed = MagicMock()
        feed.get_current_price = AsyncMock(return_value=100.0)
        engine = AutonomousAlertEngine(db=db, price_feed=feed, settings=settings)
        bot = DiscordAlertBot(engine=engine, settings=settings)
        bot._register_commands()
        bots.append(bot)
        return bot

    yield _make
    for bot in bots:
        await bot.close()


# --- Messages -------------------------------------------------------------------------------------


def test_every_message_exists_in_both_languages_with_the_same_placeholders():
    def placeholders(text):
        return {name for _, name, _, _ in string.Formatter().parse(text) if name}

    for key, texts in MESSAGES.items():
        assert set(texts) == set(SUPPORTED_LANGUAGES), key
        assert all(text.strip() for text in texts.values()), key
        if not key.endswith("json_value"):  # contains literal TradingView {{placeholders}}
            assert placeholders(texts["tr"]) == placeholders(texts["en"]), key


def test_english_messages_contain_no_turkish_letters():
    for key, texts in MESSAGES.items():
        assert not TURKISH_LETTERS.search(texts["en"]), key


def test_every_key_used_in_the_code_exists_and_no_key_is_unused():
    app_dir = Path(__file__).resolve().parent.parent / "app"
    source = "\n".join(p.read_text(encoding="utf-8") for p in app_dir.rglob("*.py") if p.name != "i18n.py")
    used = set(re.findall(r'\bt\([^()"]*(?:\([^()]*\))?[^()"]*"([a-z_]+)"', source))
    used |= set(re.findall(r'\btext\("([a-z_]+)"\)', source))
    assert used <= set(MESSAGES), used - set(MESSAGES)
    dynamic = {f"help_{part}" for c in HELP_CATEGORIES for part in (f"{c}_title", f"{c}_description")}
    dynamic |= {f"help_option_{c}" for c in HELP_CATEGORIES}
    unused = [k for k in MESSAGES if k not in dynamic and f'"{k}"' not in source]
    assert unused == []


def test_discord_length_limits():
    for key, texts in MESSAGES.items():
        for lang, text in texts.items():
            if key.startswith(("cmd_", "choice_", "help_option_")):
                assert 1 <= len(text) <= 100, (key, lang)
            elif key in ("modal_title", "modal_target", "modal_note"):
                assert len(text) <= 45, (key, lang)
            elif key.startswith("button_re") or key == "button_dismiss":
                assert len(text) <= 80, (key, lang)
    for lang in SUPPORTED_LANGUAGES:
        for category in HELP_CATEGORIES:
            embed = build_help_embed(category, lang)
            assert len(embed) <= 6000
            assert all(len(f.name) <= 256 and len(f.value) <= 1024 for f in embed.fields)


def test_help_json_template_keeps_tradingview_placeholders():
    for lang in SUPPORTED_LANGUAGES:
        values = " ".join(f.value for f in build_help_embed("tradingview", lang).fields)
        assert '"{{ticker}}"' in values and "{{close}}" in values


# --- Language selection ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "setting, locale, expected",
    [
        ("auto", discord.Locale.turkish, "tr"),
        ("auto", discord.Locale.american_english, "en"),
        ("auto", discord.Locale.german, "en"),
        ("auto", "tr", "tr"),
        ("auto", None, "tr"),
        ("tr", discord.Locale.american_english, "tr"),
        ("en", discord.Locale.turkish, "en"),
    ],
)
def test_interaction_language(setting, locale, expected):
    client = SimpleNamespace(settings=Settings(_env_file=None, BOT_LANGUAGE=setting))
    assert interaction_language(SimpleNamespace(client=client, locale=locale)) == expected


def test_alert_and_server_language():
    auto, turkish = Settings(_env_file=None), Settings(_env_file=None, BOT_LANGUAGE="tr")
    assert alert_language(SimpleNamespace(lang="en"), auto) == "en"
    assert alert_language(SimpleNamespace(lang=None), auto) == "tr"  # alerts from before language support
    assert alert_language(SimpleNamespace(lang="en"), turkish) == "tr"
    assert (server_language(auto), server_language(turkish)) == ("en", "tr")


def test_bot_language_setting_is_validated():
    assert Settings(_env_file=None, BOT_LANGUAGE=" EN ").BOT_LANGUAGE == "en"
    assert Settings(_env_file=None, BOT_LANGUAGE="").BOT_LANGUAGE == "auto"
    with pytest.raises(ValidationError):
        Settings(_env_file=None, BOT_LANGUAGE="de")


# --- Database -------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_existing_database_gains_lang_column_and_keeps_alerts(tmp_path):
    path = str(tmp_path / "old.db")
    async with aiosqlite.connect(path) as conn:
        await conn.execute(
            """CREATE TABLE alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT NOT NULL, user_name TEXT NOT NULL,
                channel_id TEXT NOT NULL, guild_id TEXT, symbol TEXT NOT NULL, asset_type TEXT NOT NULL,
                target_price REAL NOT NULL, initial_price REAL NOT NULL, direction TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'ACTIVE', created_at TEXT NOT NULL, triggered_at TEXT,
                note TEXT, notify_dm INTEGER DEFAULT 0)"""
        )
        await conn.execute(
            "INSERT INTO alerts (user_id, user_name, channel_id, symbol, asset_type, target_price, initial_price,"
            " direction, created_at) VALUES ('1','u','2','BTCUSDT','CRYPTO',2,1,'ABOVE','2026-10-01T00:00:00+00:00')"
        )
        await conn.commit()

    db = AlertDatabase(path)
    await db.init_db()
    await db.init_db()  # running the migration again must be harmless
    (old,) = await db.get_active_alerts()
    assert (old.symbol, old.lang) == ("BTCUSDT", None)


# --- Engine messages ------------------------------------------------------------------------------


def test_target_price_errors_and_note_follow_language():
    assert parse_target_price_input("+5%", 100.0, lang="en")[1] == "(+5% target)"
    assert parse_target_price_input("+5%", 100.0, lang="tr")[1] == "(+5% hedefi)"
    for bad in ("", "abc", "0%", "x%", "-100%", "-5", True, -1.0):
        price, message = parse_target_price_input(bad, 100.0, lang="en")
        assert price is None and message and not TURKISH_LETTERS.search(message), bad
    # User input containing braces must not be treated as a placeholder
    assert "{value}" in parse_target_price_input("{value}", 100.0, lang="en")[1]


# --- Bot replies ----------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_all_commands_reply_in_the_users_language(make_bot):
    bot = await make_bot()
    alert, watchlist = bot.tree.get_command("alert"), bot.tree.get_command("watchlist")

    async def run_all(locale):
        texts = []

        async def run(command, **kwargs):
            interaction = _interaction(locale, bot)
            await command.callback(interaction, **kwargs)
            texts.append(_visible_text(interaction.followup.send.call_args))

        await run(alert.get_command("list"))  # empty
        await run(alert.get_command("set"), symbol="BTC", target_price="+5%", note="note", dm=True)
        await run(alert.get_command("set"), symbol="BTC", target_price="abc")
        await run(alert.get_command("set"), symbol="BTC", target_price="100")
        await run(alert.get_command("list"))
        await run(alert.get_command("delete"), alert_id=99999)
        await run(alert.get_command("clear"), scope="ACTIVE")
        await run(alert.get_command("clear"), scope="TRIGGERED")
        await run(bot.tree.get_command("price"), symbol="BTC")
        await run(watchlist.get_command("show"))  # empty
        await run(watchlist.get_command("add"), symbol="BTC")
        await run(watchlist.get_command("add"), symbol="BTC")  # already there
        await run(watchlist.get_command("show"))
        await run(watchlist.get_command("remove"), symbol="BTC")
        await run(watchlist.get_command("remove"), symbol="BTC")  # not there
        await run(bot.tree.get_command("help"))
        await run(bot.tree.get_command("stats"))
        return texts

    english = await run_all(discord.Locale.american_english)
    turkish = await run_all(discord.Locale.turkish)
    for en_text, tr_text in zip(english, turkish):
        assert not TURKISH_LETTERS.search(en_text), en_text
        assert en_text != tr_text
    assert "Alert Set: BTCUSDT" in english[1] and "(+5% target)" in english[1]
    assert "Alarm Kuruldu: BTCUSDT" in turkish[1] and "(+5% hedefi)" in turkish[1]


@pytest.mark.asyncio
async def test_triggered_alert_uses_the_language_it_was_created_in(make_bot):
    bot = await make_bot()
    set_command = bot.tree.get_command("alert").get_command("set")
    channel = MagicMock()
    channel.send = AsyncMock()

    sent = {}
    for locale, lang in ((discord.Locale.american_english, "en"), (discord.Locale.turkish, "tr")):
        await set_command.callback(_interaction(locale, bot), symbol="BTC", target_price="+5%")
        record = (await bot.engine.db.get_user_alerts("111"))[0]
        assert record.lang == lang
        with patch.object(bot, "is_closed", return_value=False), patch.object(bot, "is_ready", return_value=True), \
             patch.object(bot, "get_channel", return_value=channel):
            assert await bot.dispatch_alert_notification(record, 106.0) is True
        sent[lang] = _visible_text(channel.send.call_args)

    assert "PRICE ALERT TRIGGERED" in sent["en"] and "Re-arm" in sent["en"] and "Dismiss" in sent["en"]
    assert not TURKISH_LETTERS.search(sent["en"])
    assert "FİYAT ALARMI TETİKLENDİ" in sent["tr"] and "Yeniden Kur" in sent["tr"]


@pytest.mark.asyncio
async def test_rearm_button_opens_modal_in_the_users_language_and_saves_it(make_bot):
    bot = await make_bot()
    set_command = bot.tree.get_command("alert").get_command("set")
    await set_command.callback(_interaction(discord.Locale.turkish, bot), symbol="BTC", target_price="105")
    record = (await bot.engine.db.get_user_alerts("111"))[0]

    interaction = _interaction(discord.Locale.american_english, bot)
    await AlertActionView(bot.engine, record).rearm_button.callback(interaction)
    modal = interaction.response.send_modal.call_args.args[0]
    payload = modal.to_dict()
    assert payload["title"] == "🔄 Re-arm Alert"
    labels = [row["components"][0]["label"] for row in payload["components"]]
    assert labels == ["Target Price or Change", "Note (Optional)"]

    modal.target_price._value, modal.note._value = "+10%", ""
    submit = _interaction(discord.Locale.american_english, bot)
    await modal.on_submit(submit)
    assert "is active again" in submit.followup.send.call_args.kwargs["content"]
    assert (await bot.engine.db.get_user_alerts("111"))[0].lang == "en"


@pytest.mark.asyncio
async def test_help_menu_keeps_its_language(make_bot):
    await make_bot()
    for lang, title in (("en", "🎯 Price Alert Commands (/alert)"), ("tr", "🎯 Fiyat Alarmı Komutları (/alert)")):
        select = HelpView(lang).children[0]
        interaction = _interaction(discord.Locale.american_english)
        with patch.object(type(select), "values", new=["alerts"]):
            await select.callback(interaction)
        assert interaction.response.edit_message.call_args.kwargs["embed"].title == title


@pytest.mark.asyncio
async def test_bot_language_setting_overrides_the_users_language(make_bot):
    bot = await make_bot(BOT_LANGUAGE="tr")
    interaction = _interaction(discord.Locale.american_english, bot)
    await bot.tree.get_command("stats").callback(interaction)
    assert "Sistem ve Bot İstatistikleri" in _visible_text(interaction.followup.send.call_args)
    assert bot.tree.get_command("price").description == t("tr", "cmd_price")


@pytest.mark.asyncio
async def test_command_payload_sent_to_discord_is_english_with_turkish_localizations(make_bot):
    bot = await make_bot()
    translator = CommandTranslator()
    alert = await bot.tree.get_command("alert").get_translated_payload(bot.tree, translator)

    def check(node):
        assert not TURKISH_LETTERS.search(node["description"]), node["description"]
        assert set(node["description_localizations"]) == {"tr"}
        assert not node.get("name_localizations")  # command names stay the same in every language
        for choice in node.get("choices", []):
            assert not TURKISH_LETTERS.search(choice["name"])
            assert set(choice["name_localizations"]) == {"tr"}
        for option in node.get("options", []):
            check(option)

    check(alert)
    assert alert["description_localizations"]["tr"] == t("tr", "cmd_alert")
    for name in ("watchlist", "price", "help", "stats"):
        check(await bot.tree.get_command(name).get_translated_payload(bot.tree, translator))


# --- Autocomplete and webhooks --------------------------------------------------------------------


@pytest.mark.asyncio
async def test_autocomplete_labels_follow_language():
    values = {value for _, value in AUTOCOMPLETE_PRESETS}
    assert set(ENGLISH_LABELS) <= values
    assert not any(TURKISH_LETTERS.search(label) or len(label) > 100 for label in ENGLISH_LABELS.values())

    assert ("GOLD / XAU (Gold / GC=F)", "GOLD") in get_symbol_autocomplete("gold", lang="en")
    assert ("GOLD / XAU (Ons Altın / GC=F)", "GOLD") in get_symbol_autocomplete("gold", lang="tr")
    assert "USDJPY" in [v for _, v in await get_symbol_autocomplete_async("japanese", lang="en")]
    assert (await get_symbol_autocomplete_async("CUSTOMTICKER123", lang="en"))[0][0] == "Custom Symbol: CUSTOMTICKER123"


@pytest.mark.asyncio
@pytest.mark.parametrize("lang, expected", [("en", ["💵 Price", "🎯 Strategy", "⏱ Timeframe"]),
                                            ("tr", ["💵 Fiyat", "🎯 Strateji", "⏱ Zaman Dilimi"])])
async def test_tradingview_embed_field_names_follow_language(lang, expected):
    channel = MagicMock()
    channel.send = AsyncMock()
    bot = MagicMock()
    bot.is_closed.return_value, bot.is_ready.return_value = False, True
    bot.get_channel.return_value = channel
    provider = DiscordBotNotificationProvider(bot=bot, channel_id=1, lang=lang)
    assert await provider.send(AlertPayload(ticker="BTC", action="BUY", price=1.0, strategy="S", timeframe="15"))
    assert [f.name for f in channel.send.call_args.kwargs["embed"].fields] == expected
