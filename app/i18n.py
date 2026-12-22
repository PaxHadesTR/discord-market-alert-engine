"""Turkish / English texts shown to Discord users, and the rules that pick a language.

Every key must exist in both languages with the same placeholders (enforced by tests/test_i18n.py).
"""
from typing import Any, Dict, Optional

import discord
from discord import app_commands

TURKISH = "tr"
ENGLISH = "en"
SUPPORTED_LANGUAGES = (TURKISH, ENGLISH)

# Used when the user's language is unknown: alerts stored before language support existed were all Turkish.
LEGACY_LANGUAGE = TURKISH


def forced_language(settings: Any) -> Optional[str]:
    """Return the language fixed by BOT_LANGUAGE, or None when it is 'auto'."""
    value = getattr(settings, "BOT_LANGUAGE", None)
    return value if isinstance(value, str) and value in SUPPORTED_LANGUAGES else None


def server_language(settings: Any) -> str:
    """Language for texts that have no single reader (bot presence, TradingView webhook embeds)."""
    return forced_language(settings) or ENGLISH


def interaction_language(interaction: Any) -> str:
    """Pick the reply language: BOT_LANGUAGE if fixed, otherwise the user's Discord client language."""
    forced = forced_language(getattr(getattr(interaction, "client", None), "settings", None))
    if forced:
        return forced
    locale = getattr(interaction, "locale", None)
    if not isinstance(locale, (str, discord.Locale)):
        return LEGACY_LANGUAGE
    return TURKISH if str(locale).lower().startswith("tr") else ENGLISH


def alert_language(alert: Any, settings: Any) -> str:
    """Pick the language of a triggered alert: BOT_LANGUAGE if fixed, otherwise the one saved with the alert."""
    lang = getattr(alert, "lang", None)
    return forced_language(settings) or (lang if lang in SUPPORTED_LANGUAGES else LEGACY_LANGUAGE)


def t(lang: str, key: str, **values: Any) -> str:
    """Return the text for `key`, filling its placeholders."""
    text = MESSAGES[key][lang]
    return text.format(**values) if values else text


class CommandTranslator(app_commands.Translator):
    """Supplies Turkish command descriptions and choice names to Discord; the defaults are English."""

    async def translate(
        self,
        string: app_commands.locale_str,
        locale: discord.Locale,
        context: app_commands.TranslationContextTypes,
    ) -> Optional[str]:
        key = string.extras.get("key")
        if key is None or locale is not discord.Locale.turkish:
            return None
        return t(TURKISH, key)


_EXAMPLE_JSON = (
    "```json\n"
    "{\n"
    '  "ticker": "{{ticker}}",\n'
    '  "action": "{{strategy.order.action}}",\n'
    '  "price": {{close}},\n'
    '  "strategy": "SuperTrend 15m",\n'
    '  "timeframe": "{{interval}}",\n'
    '  "message": "%s"\n'
    "}\n"
    "```"
)

MESSAGES: Dict[str, Dict[str, str]] = {
    # --- Shared ---
    "price_unavailable": {"tr": "*Alınamadı*", "en": "*Unavailable*"},
    "direction_above": {"tr": "Yükseliş Kırılımı (ABOVE)", "en": "Upward Break (ABOVE)"},
    "direction_below": {"tr": "Düşüş Kırılımı (BELOW)", "en": "Downward Break (BELOW)"},
    "presence": {"tr": "Piyasalar | /alert | /help", "en": "Markets | /alert | /help"},
    "custom_symbol": {"tr": "Özel Sembol: {symbol}", "en": "Custom Symbol: {symbol}"},
    # --- Errors ---
    "error_proxy": {
        "tr": (
            "⚠️ **Geçici Proxy Bağlantı Hatası (503):**\n"
            "> Discord proxy bağlantısında (`{proxy}`) anlık bir rota yenilenmesi veya kesinti yaşandı.\n"
            "> Lütfen **5-10 saniye bekleyip komutu tekrar deneyin**. Sorun devam ederse sunucudaki `spoof-dpi` / `warp` konteynerlerini kontrol edin."
        ),
        "en": (
            "⚠️ **Temporary Proxy Connection Error (503):**\n"
            "> The Discord proxy connection (`{proxy}`) was briefly interrupted or rerouted.\n"
            "> Please **wait 5-10 seconds and try the command again**. If it keeps happening, check the `spoof-dpi` / `warp` containers on the server."
        ),
    },
    "error_unexpected": {
        "tr": "⚠️ Komut işlenirken beklenmeyen bir hata oluştu. Lütfen tekrar deneyin.",
        "en": "⚠️ Something went wrong while running the command. Please try again.",
    },
    # --- Target price parsing ---
    "target_not_number": {
        "tr": "Hedef fiyat 0'dan büyük geçerli bir sayı olmalıdır.",
        "en": "The target price must be a valid number greater than 0.",
    },
    "target_not_positive": {
        "tr": "Hedef fiyat 0'dan büyük sonlu ve pozitif bir sayı olmalıdır.",
        "en": "The target price must be a finite number greater than 0.",
    },
    "target_empty": {"tr": "Hedef fiyat boş bırakılamaz.", "en": "The target price cannot be empty."},
    "target_bad_percent": {
        "tr": "Geçersiz yüzde formatı: '{value}'. Örnek: +5% veya -3%",
        "en": "Invalid percentage: '{value}'. Examples: +5% or -3%",
    },
    "target_zero_percent": {
        "tr": "Yüzdesel hedef değişim %0 olamaz.",
        "en": "The percentage change cannot be 0%.",
    },
    "target_below_zero": {
        "tr": "Hesaplanan hedef fiyat 0 veya altına düştü.",
        "en": "The calculated target price is 0 or lower.",
    },
    "target_bad_price": {
        "tr": "Geçersiz fiyat formatı: '{value}'. Örnekler: 70000, 150.5, +5%, -3%, 70k",
        "en": "Invalid price: '{value}'. Examples: 70000, 150.5, +5%, -3%, 70k",
    },
    "target_percent_note": {"tr": "({percent}% hedefi)", "en": "({percent}% target)"},
    # --- Alert creation ---
    "create_quota_global": {
        "tr": "Sistem genel alarm kotası dolu! (Aktif: {active}/{limit}). Lütfen eski alarmları temizleyin.",
        "en": "The bot has reached its total alert limit! (Active: {active}/{limit}). Please clear old alerts.",
    },
    "create_quota_user": {
        "tr": "Kişisel aktif alarm limitinize ({active}/{limit}) ulaştınız! Lütfen `/alert list` veya `/alert clear` ile eski alarmları temizleyin.",
        "en": "You have reached your active alert limit ({active}/{limit})! Please remove old alerts with `/alert list` or `/alert clear`.",
    },
    "create_no_price": {
        "tr": "**{symbol}** sembolü için anlık fiyat alınamadı. Lütfen sembol adını kontrol edin (örn: BTCUSDT, THYAO, USDTRY, GOLD, NASDAQ).",
        "en": "Could not get a price for **{symbol}**. Please check the symbol (e.g. BTCUSDT, AAPL, EURUSD, GOLD, NASDAQ).",
    },
    "create_already_there": {
        "tr": "Hedef fiyat (${target}) şu anki piyasa fiyatına (${current}) zaten eşit!",
        "en": "The target price (${target}) is already equal to the current price (${current})!",
    },
    "create_ok": {"tr": "Alarm başarıyla oluşturuldu.", "en": "Alert created."},
    # --- Alert set ---
    "set_title": {"tr": "🎯 Alarm Kuruldu: {symbol}", "en": "🎯 Alert Set: {symbol}"},
    "set_current_price": {"tr": "💵 Güncel Fiyat", "en": "💵 Current Price"},
    "set_direction": {"tr": "📊 Beklenen Yön", "en": "📊 Expected Direction"},
    "set_note": {"tr": "📝 Not", "en": "📝 Note"},
    "set_dm_badge": {"tr": " • 📬 DM Bildirimi Aktif", "en": " • 📬 DM Notification On"},
    "set_footer": {"tr": "Alarm ID: #{id} • {asset_type}{dm_badge}", "en": "Alert ID: #{id} • {asset_type}{dm_badge}"},
    "target_price": {"tr": "🎯 Hedef Fiyat", "en": "🎯 Target Price"},
    # --- Alert list / clear / delete ---
    "list_empty": {
        "tr": "📭 Bu kategoride kayıtlı alarmınız bulunmamaktadır.",
        "en": "📭 You have no alerts in this category.",
    },
    "list_title": {"tr": "📋 Alarmlarınız ({count} adet)", "en": "📋 Your Alerts ({count})"},
    "list_distance": {"tr": " (Fark: `{distance}%`)", "en": " (Distance: `{distance}%`)"},
    "list_now": {"tr": "Anlık: `{price}`", "en": "Now: `{price}`"},
    "list_initial": {"tr": "Başlangıç: `{price}`", "en": "Start: `{price}`"},
    "list_status": {"tr": "Durum: `{status}`", "en": "Status: `{status}`"},
    "list_footer": {
        "tr": "İlk 15 alarm listeleniyor. Toplam: {count}",
        "en": "Showing the first 15 alerts. Total: {count}",
    },
    "clear_done_triggered": {
        "tr": "🗑 **{count}** adet Tetiklenmiş alarm başarıyla temizlendi.",
        "en": "🗑 Triggered alerts cleared: **{count}**",
    },
    "clear_done_active": {
        "tr": "🗑 **{count}** adet Aktif alarm başarıyla temizlendi.",
        "en": "🗑 Active alerts cleared: **{count}**",
    },
    "clear_done_all": {
        "tr": "🗑 **{count}** adet Tüm alarm başarıyla temizlendi.",
        "en": "🗑 Alerts cleared: **{count}**",
    },
    "clear_none": {"tr": "ℹ️ Temizlenecek uygun alarm bulunamadı.", "en": "ℹ️ There are no alerts to clear."},
    "delete_done": {"tr": "🗑 ID `#{id}` numaralı alarm iptal edildi.", "en": "🗑 Alert `#{id}` was cancelled."},
    "delete_not_found": {
        "tr": "❌ `#{id}` ID'li aktif bir alarmınız bulunamadı.",
        "en": "❌ You have no active alert with ID `#{id}`.",
    },
    "dropdown_placeholder": {"tr": "Silmek istediğiniz alarmı seçin...", "en": "Choose an alert to delete..."},
    "dropdown_initial": {"tr": "Başlangıç: {price}", "en": "Start: {price}"},
    "dropdown_not_yours": {
        "tr": "❌ Sadece kendi alarmlarınızı silebilirsiniz.",
        "en": "❌ You can only delete your own alerts.",
    },
    "dropdown_done": {
        "tr": "✅ `#{id}` ID'li alarm başarıyla iptal edildi ve silindi.",
        "en": "✅ Alert `#{id}` was cancelled and removed.",
    },
    "dropdown_failed": {
        "tr": "❌ Alarm silinirken bir hata oluştu veya zaten silinmiş.",
        "en": "❌ The alert could not be deleted, or it was already deleted.",
    },
    # --- Triggered alert, buttons and re-arm modal ---
    "trigger_title": {"tr": "{icon} FİYAT ALARMI TETİKLENDİ: {symbol}", "en": "{icon} PRICE ALERT TRIGGERED: {symbol}"},
    "trigger_description": {
        "tr": "> **{symbol}** hedef fiyata ulaştı!{change}",
        "en": "> **{symbol}** reached its target price!{change}",
    },
    "trigger_price": {"tr": "⚡ Tetiklenme Fiyatı", "en": "⚡ Trigger Price"},
    "trigger_initial": {"tr": "💵 Başlangıç Fiyatı", "en": "💵 Starting Price"},
    "trigger_direction": {"tr": "📊 Hareket Yönü", "en": "📊 Direction"},
    "trigger_note": {"tr": "📝 Hatırlatıcı Not", "en": "📝 Note"},
    "trigger_footer": {"tr": "Alarm ID: #{id} • Market Alert Engine", "en": "Alert ID: #{id} • Market Alert Engine"},
    "trigger_dm": {"tr": "🔔 **Fiyat Alarmınız Tetiklendi!**", "en": "🔔 **Your Price Alert Was Triggered!**"},
    "button_rearm": {"tr": "🔄 Yeniden Kur", "en": "🔄 Re-arm"},
    "button_dismiss": {"tr": "🗑 Kapat", "en": "🗑 Dismiss"},
    "button_alert_missing": {
        "tr": "ℹ️ Bu alarm kaydı artık bulunamadı (silinmiş veya temizlenmiş olabilir).",
        "en": "ℹ️ This alert no longer exists (it may have been deleted or cleared).",
    },
    "button_not_owner": {
        "tr": "❌ Bu alarm sadece sahibi tarafından yönetilebilir.",
        "en": "❌ Only the owner of this alert can manage it.",
    },
    "modal_title": {"tr": "🔄 Alarmı Yeniden Kur", "en": "🔄 Re-arm Alert"},
    "modal_target": {"tr": "Hedef Fiyat veya Değişim", "en": "Target Price or Change"},
    "modal_target_hint": {"tr": "Örn: 72000, 150.5, +5%, -3%, 70k", "en": "e.g. 72000, 150.5, +5%, -3%, 70k"},
    "modal_note": {"tr": "Hatırlatıcı Not (İsteğe Bağlı)", "en": "Note (Optional)"},
    "modal_note_hint": {"tr": "Örn: Direnç kırılımı, kâr al...", "en": "e.g. Resistance breakout, take profit..."},
    "rearm_done": {
        "tr": (
            "✅ **{symbol}** için alarm yeniden aktif edildi!\n"
            "🎯 **Hedef:** `{target}` | 📊 **Yön:** `{direction}` | 🆔 ID: `#{id}`"
        ),
        "en": (
            "✅ The alert for **{symbol}** is active again!\n"
            "🎯 **Target:** `{target}` | 📊 **Direction:** `{direction}` | 🆔 ID: `#{id}`"
        ),
    },
    "rearm_failed": {"tr": "❌ Alarm kurulamadı: {reason}", "en": "❌ The alert could not be set: {reason}"},
    # --- Price & watchlist ---
    "price_failed": {
        "tr": "❌ **{symbol}** için anlık fiyat alınamadı.",
        "en": "❌ Could not get a price for **{symbol}**.",
    },
    "price_title": {"tr": "💰 Fiyat Bilgisi: {symbol}", "en": "💰 Price: {symbol}"},
    "price_value": {"tr": "Anlık Değer", "en": "Current Price"},
    "watchlist_empty": {
        "tr": "📭 Takip listeniz boş! `/watchlist add symbol:BTC` komutu ile semboller ekleyebilirsiniz.",
        "en": "📭 Your watchlist is empty! Add symbols with `/watchlist add symbol:BTC`.",
    },
    "watchlist_title": {"tr": "⭐ Kişisel Takip Listeniz", "en": "⭐ Your Watchlist"},
    "watchlist_description": {
        "tr": "Listenizdeki varlıkların güncel anlık fiyatları:",
        "en": "Current prices of the assets on your list:",
    },
    "watchlist_footer_truncated": {
        "tr": "İlk {shown} / {count} varlık gösteriliyor (kısaltıldı) • /watchlist",
        "en": "Showing the first {shown} of {count} assets • /watchlist",
    },
    "watchlist_footer": {"tr": "Toplam: {count} varlık • /watchlist", "en": "Total assets: {count} • /watchlist"},
    "watchlist_invalid": {
        "tr": "❌ Geçersiz sembol formatı. Lütfen geçerli bir sembol girin (örn: BTC, THYAO, GOLD).",
        "en": "❌ Invalid symbol. Please enter a valid one (e.g. BTC, AAPL, GOLD).",
    },
    "watchlist_exists": {
        "tr": "ℹ️ **{symbol}** zaten takip listenizde kayıtlı.",
        "en": "ℹ️ **{symbol}** is already on your watchlist.",
    },
    "watchlist_full": {
        "tr": "❌ Takip listesi limitine ({limit}) ulaştınız. Yeni sembol eklemek için önce `/watchlist remove` kullanın.",
        "en": "❌ Your watchlist is full ({limit}). Use `/watchlist remove` before adding a new symbol.",
    },
    "watchlist_added": {
        "tr": "⭐ **{symbol}** takip listenize eklendi!{price}",
        "en": "⭐ **{symbol}** was added to your watchlist!{price}",
    },
    "watchlist_added_price": {"tr": " (Anlık: `{price}`)", "en": " (Now: `{price}`)"},
    "watchlist_removed": {
        "tr": "🗑 **{symbol}** takip listenizden çıkarıldı.",
        "en": "🗑 **{symbol}** was removed from your watchlist.",
    },
    "watchlist_not_found": {
        "tr": "❌ **{symbol}** takip listenizde bulunamadı.",
        "en": "❌ **{symbol}** is not on your watchlist.",
    },
    # --- Stats ---
    "stats_title": {"tr": "📊 Sistem ve Bot İstatistikleri", "en": "📊 System & Bot Statistics"},
    "stats_ping": {"tr": "🏓 Ağ Gecikmesi (Ping)", "en": "🏓 Network Latency (Ping)"},
    "stats_uptime": {"tr": "⏱ Çalışma Süresi (Uptime)", "en": "⏱ Uptime"},
    "stats_uptime_value": {"tr": "`{hours}s {minutes}d {seconds}sn`", "en": "`{hours}h {minutes}m {seconds}s`"},
    "stats_active": {"tr": "🟢 Aktif Alarmlar", "en": "🟢 Active Alerts"},
    "stats_triggered": {"tr": "⚡ Tetiklenmiş Alarmlar", "en": "⚡ Triggered Alerts"},
    "stats_watchlist": {"tr": "⭐ Takip Listesi Varlıkları", "en": "⭐ Watchlist Assets"},
    "stats_count": {"tr": "`{count}` adet", "en": "`{count}`"},
    "stats_feed": {"tr": "🌐 Piyasa Beslemesi", "en": "🌐 Market Feed"},
    # --- TradingView webhook embeds ---
    "webhook_price": {"tr": "💵 Fiyat", "en": "💵 Price"},
    "webhook_strategy": {"tr": "🎯 Strateji", "en": "🎯 Strategy"},
    "webhook_timeframe": {"tr": "⏱ Zaman Dilimi", "en": "⏱ Timeframe"},
    # --- Help ---
    "help_title": {"tr": "📖 TradingView & Market Alert Bot Rehberi", "en": "📖 TradingView & Market Alert Bot Guide"},
    "help_description": {
        "tr": (
            "Aşağıdaki açılır menüden ilgilendiğiniz kategoriyi seçerek detaylı bilgi edinebilirsiniz:\n\n"
            "• 🚀 **Genel Bakış & Hızlı Başlangıç**\n"
            "• 🎯 **Fiyat Alarmları (`/alert`)**\n"
            "• 💰 **Fiyat & Takip Listesi (`/price`, `/watchlist`)**\n"
            "• 📊 **Desteklenen Semboller & Örnekler**\n"
            "• 🔔 **TradingView Webhook Entegrasyonu**"
        ),
        "en": (
            "Pick a category from the menu below for details:\n\n"
            "• 🚀 **Overview & Quick Start**\n"
            "• 🎯 **Price Alerts (`/alert`)**\n"
            "• 💰 **Prices & Watchlist (`/price`, `/watchlist`)**\n"
            "• 📊 **Supported Symbols & Examples**\n"
            "• 🔔 **TradingView Webhook Integration**"
        ),
    },
    "help_footer": {
        "tr": "Bir kategori seçmek için aşağıdaki menüyü kullanın.",
        "en": "Use the menu below to pick a category.",
    },
    "help_placeholder": {"tr": "Bir yardım kategorisi seçin...", "en": "Choose a help category..."},
    "help_option_overview": {"tr": "Genel Bakış & Hızlı Başlangıç", "en": "Overview & Quick Start"},
    "help_option_alerts": {"tr": "Fiyat Alarmları (/alert)", "en": "Price Alerts (/alert)"},
    "help_option_market": {"tr": "Fiyat & Takip Listesi (/price, /watchlist)", "en": "Prices & Watchlist (/price, /watchlist)"},
    "help_option_symbols": {"tr": "Desteklenen Semboller & Örnekler", "en": "Supported Symbols & Examples"},
    "help_option_tradingview": {"tr": "TradingView Webhook Entegrasyonu", "en": "TradingView Webhook Integration"},
    "help_category_footer": {
        "tr": "Daha fazla yardım için /help komutunu tekrar çalıştırabilirsiniz.",
        "en": "Run /help again whenever you need more help.",
    },
    "help_overview_title": {
        "tr": "🚀 TradingView & Autonomous Market Bot Rehberi",
        "en": "🚀 TradingView & Autonomous Market Bot Guide",
    },
    "help_overview_description": {
        "tr": (
            "Bu bot; Kripto, Borsa İstanbul (BIST), Emtia (Altın, Petrol), Dünya Endeksleri ve Döviz kurlarını "
            "7/24 otonom olarak takip eden ve TradingView webhook sinyallerini Discord kanalınıza ileten profesyonel bir asistandır."
        ),
        "en": (
            "This bot watches crypto, US and global stocks, Borsa Istanbul (BIST), commodities (gold, oil), world indices "
            "and exchange rates 24/7, and forwards TradingView webhook signals to your Discord channel."
        ),
    },
    "help_overview_name": {"tr": "⚡ Temel Yetenekler", "en": "⚡ What It Can Do"},
    "help_overview_value": {
        "tr": (
            "• **Otonom Fiyat Alarmları:** İstediğiniz fiyata veya yüzdesel değişime (`+5%`, `-3%`) alarm kurun.\n"
            "• **Geniş Varlık Yelpazesi:** 210+ Kripto, 560+ BIST hissesi, 390+ ABD/Global hisse & ETF (`MU`, `SPCX`, `NVDA`, `SMH`, `IBIT`), Altın, Petrol, Döviz ve canlı global arama.\n"
            "• **Kişisel Takip Listesi:** `/watchlist` ile portföyünüzün anlık değerlerini tek ekranda görün.\n"
            "• **Özel Mesaj (DM) Desteği:** Alarmları sunucu yerine doğrudan özel mesajla alın.\n"
            "• **TradingView Köprüsü:** Pine Script ve TradingView strateji sinyallerini anında iletin."
        ),
        "en": (
            "• **Price Alerts:** Set alerts for a price or a percentage move (`+5%`, `-3%`).\n"
            "• **Many Markets:** 210+ crypto assets, 390+ US/global stocks & ETFs (`MU`, `SPCX`, `NVDA`, `SMH`, `IBIT`), 560+ BIST stocks, gold, oil, forex and live global search.\n"
            "• **Personal Watchlist:** See the current prices of your assets on one screen with `/watchlist`.\n"
            "• **Direct Messages (DM):** Get alerts by direct message instead of in the server.\n"
            "• **TradingView Bridge:** Forward Pine Script and TradingView strategy signals instantly."
        ),
    },
    "help_alerts_title": {"tr": "🎯 Fiyat Alarmı Komutları (/alert)", "en": "🎯 Price Alert Commands (/alert)"},
    "help_alerts_description": {
        "tr": "İstediğiniz varlık için anlık fiyat takip alarmları oluşturun ve yönetin:",
        "en": "Create and manage price alerts for any asset:",
    },
    "help_alerts_set": {
        "tr": (
            "Yeni bir alarm kurar.\n"
            "• **Fiyat Örnekleri:** `70000`, `150.5`, `310,50`, `70k`\n"
            "• **Yüzdesel Hedef:** `+5%` (anlık fiyattan %5 yukarı), `-3%` (%3 düşüş)\n"
            "• **Parametreler:** `symbol`, `target_price`, `note` (isteğe bağlı), `dm: True` (isteğe bağlı)"
        ),
        "en": (
            "Creates a new alert.\n"
            "• **Price examples:** `70000`, `150.5`, `310,50`, `70k`\n"
            "• **Percentage target:** `+5%` (5% above the current price), `-3%` (3% below)\n"
            "• **Parameters:** `symbol`, `target_price`, `note` (optional), `dm: True` (optional)"
        ),
    },
    "help_alerts_list": {
        "tr": "Kurduğunuz alarmları, anlık piyasa fiyatını ve hedefe olan mesafeyi listeler. Açılır menüden tek tıkla silebilirsiniz.",
        "en": "Lists your alerts with the current price and the distance to the target. You can delete one from the dropdown menu.",
    },
    "help_alerts_clear": {
        "tr": "Tetiklenmiş eski alarmlarınızı veya tüm alarmlarınızı topluca temizler.",
        "en": "Clears your triggered alerts, or all of your alerts, at once.",
    },
    "help_alerts_delete": {
        "tr": "Belirli bir alarmı ID numarasıyla iptal eder (Örn: `/alert delete alert_id:5`).",
        "en": "Cancels one alert by its ID (e.g. `/alert delete alert_id:5`).",
    },
    "help_market_title": {"tr": "💰 Fiyat Sorgulama & Takip Listesi", "en": "💰 Prices & Watchlist"},
    "help_market_price": {
        "tr": (
            "Herhangi bir sembolün güncel fiyatını anında sorgular.\n"
            "• **Örnekler:** `/price symbol:BTC`, `/price symbol:THYAO`, `/price symbol:GOLD`, `/price symbol:NASDAQ`"
        ),
        "en": (
            "Shows the current price of any symbol.\n"
            "• **Examples:** `/price symbol:BTC`, `/price symbol:AAPL`, `/price symbol:GOLD`, `/price symbol:NASDAQ`"
        ),
    },
    "help_market_show": {
        "tr": "Kişisel listenizdeki tüm hisse, kripto ve emtiaların güncel fiyatlarını tablo halinde gösterir.",
        "en": "Shows the current prices of all the stocks, crypto and commodities on your list.",
    },
    "help_market_edit": {
        "tr": (
            "• `/watchlist add symbol:BTC` -> Takip listenize ekler.\n"
            "• `/watchlist remove symbol:BTC` -> Listenizden çıkarır."
        ),
        "en": (
            "• `/watchlist add symbol:BTC` -> Adds it to your watchlist.\n"
            "• `/watchlist remove symbol:BTC` -> Removes it from your watchlist."
        ),
    },
    "help_symbols_title": {"tr": "📊 Desteklenen Sembol Formatları", "en": "📊 Supported Symbol Formats"},
    "help_symbols_description": {
        "tr": "Sembolleri yazarken Discord otomatik tamamlama (Autocomplete) önerilerini kullanabilirsiniz:",
        "en": "Discord suggests matching symbols while you type:",
    },
    "help_symbols_crypto": {"tr": "🪙 Kripto Paralar (Binance + Yahoo)", "en": "🪙 Crypto (Binance + Yahoo)"},
    "help_symbols_crypto_value": {
        "tr": "`BTC`, `ETH`, `SOL`, `HYPE`, `PEPE`, `SUI`, `AVAX`, `DOGE`, `XRP`, `RENDER`, `TAO`, `NEAR`, `PAXG`, `TON`, `KAS`, `XMR` vb. (Tüm 500+ Binance USDT paritesi canlı desteklenir).",
        "en": "`BTC`, `ETH`, `SOL`, `HYPE`, `PEPE`, `SUI`, `AVAX`, `DOGE`, `XRP`, `RENDER`, `TAO`, `NEAR`, `PAXG`, `TON`, `KAS`, `XMR` and more (all 500+ Binance USDT pairs work live).",
    },
    "help_symbols_stocks": {"tr": "🇺🇸 ABD, Global Hisseler & ETF'ler", "en": "🇺🇸 US & Global Stocks & ETFs"},
    "help_symbols_stocks_value": {
        "tr": "`NVDA`, `MU` (Micron), `SPCX` (SpaceX), `AAPL`, `TSLA`, `MSFT`, `PLTR`, `AMD`, `RKLB`, `ASTS`, `OKLO`, `IONQ`, `SMH`, `IBIT`, `RHM.DE`, `MC.PA` vb. (Borsa öneki destekli: `NASDAQ:DASH`, `NYSE:AR`).",
        "en": "`NVDA`, `MU` (Micron), `SPCX` (SpaceX), `AAPL`, `TSLA`, `MSFT`, `PLTR`, `AMD`, `RKLB`, `ASTS`, `OKLO`, `IONQ`, `SMH`, `IBIT`, `RHM.DE`, `MC.PA` and more (exchange prefixes work too: `NASDAQ:DASH`, `NYSE:AR`).",
    },
    "help_symbols_bist": {"tr": "🇹🇷 Borsa İstanbul (560+ BIST Hissesi)", "en": "🇹🇷 Borsa Istanbul (560+ BIST Stocks)"},
    "help_symbols_bist_value": {
        "tr": "`THYAO`, `ASELS`, `GARAN`, `EREGL`, `SISE`, `KCHOL`, `TUPRS`, `DOAS`, `ASTOR`, `TRALT`, `XU100`, `XU030` vb. (Sonuna `.IS` yazmanız gerekmez; `BIST:LINK` desteklenir).",
        "en": "`THYAO`, `ASELS`, `GARAN`, `EREGL`, `SISE`, `KCHOL`, `TUPRS`, `DOAS`, `ASTOR`, `TRALT`, `XU100`, `XU030` and more (no `.IS` suffix needed; `BIST:LINK` works).",
    },
    "help_symbols_other": {
        "tr": "🏆 Emtialar & 🌐 Dünya Endeksleri & 💱 Döviz",
        "en": "🏆 Commodities & 🌐 World Indices & 💱 Forex",
    },
    "help_symbols_other_value": {
        "tr": "`GOLD`/`ALTIN`, `SILVER`/`GUMUS`, `BRENT`, `WTI`, `NATGAS`, `COPPER`, `NASDAQ`, `SP500`, `DJI`, `SOX`, `DAX`, `DXY`, `VIX`, `US10Y`, `USDTRY`, `EURTRY`, `EURUSD` (90+ döviz çifti).",
        "en": "`GOLD`, `SILVER`, `BRENT`, `WTI`, `NATGAS`, `COPPER`, `NASDAQ`, `SP500`, `DJI`, `SOX`, `DAX`, `DXY`, `VIX`, `US10Y`, `EURUSD`, `GBPUSD`, `USDTRY` (90+ currency pairs).",
    },
    "help_tradingview_title": {"tr": "🔔 TradingView Webhook Kurulumu", "en": "🔔 TradingView Webhook Setup"},
    "help_tradingview_description": {
        "tr": "TradingView alarmlarınızı bot üzerinden Discord'a yönlendirmek için:",
        "en": "To send your TradingView alerts to Discord through the bot:",
    },
    "help_tradingview_url": {"tr": "1. Webhook URL Formatı", "en": "1. Webhook URL Format"},
    "help_tradingview_url_value": {
        "tr": "`https://sizin-coolify-domaininiz.com/webhook/GIZLI_TOKENINIZ`\n*(Veya `?secret=GIZLI_TOKENINIZ` şeklinde)*",
        "en": "`https://your-domain.com/webhook/YOUR_SECRET_TOKEN`\n*(Or with `?secret=YOUR_SECRET_TOKEN`)*",
    },
    "help_tradingview_json": {
        "tr": "2. TradingView Alarm Mesajı (JSON Şablonu)",
        "en": "2. TradingView Alert Message (JSON Template)",
    },
    "help_tradingview_json_value": {
        "tr": _EXAMPLE_JSON % "Kesişim sinyali gerçekleşti!",
        "en": _EXAMPLE_JSON % "Crossover signal confirmed!",
    },
    "help_tradingview_text": {"tr": "3. Düz Metin Desteği", "en": "3. Plain Text"},
    "help_tradingview_text_value": {
        "tr": "JSON kullanmak istemiyorsanız TradingView mesajına doğrudan `BTCUSDT BUY 68500 Kırılım` yazabilirsiniz.",
        "en": "If you prefer not to use JSON, write `BTCUSDT BUY 68500 Breakout` directly as the TradingView message.",
    },
    # --- Slash command descriptions (Discord limit: 100 characters) ---
    "cmd_alert": {
        "tr": "Fiyat alarmı kurma, listeleme ve yönetme komutları",
        "en": "Create, list and manage price alerts",
    },
    "cmd_watchlist": {"tr": "Kişisel varlık takip listesi komutları", "en": "Manage your personal watchlist"},
    "cmd_set": {
        "tr": "Yeni bir fiyat alarmı kurar (Kripto, BIST, Altın, Döviz, Endeks)",
        "en": "Set a new price alert (crypto, stocks, gold, forex, indices)",
    },
    "cmd_set_symbol": {
        "tr": "İşlem çifti veya sembol (Örn: BTC, THYAO, USDTRY, NASDAQ, GOLD)",
        "en": "Trading pair or symbol (e.g. BTC, AAPL, EURUSD, NASDAQ, GOLD)",
    },
    "cmd_set_target": {
        "tr": "Hedef fiyat veya yüzde (Örn: 70000, 150.5, +5%, -3%, 70k)",
        "en": "Target price or percentage (e.g. 70000, 150.5, +5%, -3%, 70k)",
    },
    "cmd_set_note": {"tr": "Alarm için isteğe bağlı hatırlatıcı not", "en": "Optional note for the alert"},
    "cmd_set_dm": {
        "tr": "Tetiklendiğinde doğrudan özel mesaj (DM) ile bildirilsin mi? (Varsayılan: Hayır)",
        "en": "Notify you by direct message (DM) when triggered? (Default: No)",
    },
    "cmd_list": {
        "tr": "Kurduğunuz alarmları listeler ve tek tıkla silme menüsü sunar",
        "en": "List your alerts, with a menu to delete them",
    },
    "cmd_list_status": {
        "tr": "Listelenecek alarm durumu (Varsayılan: Sadece aktifler)",
        "en": "Which alerts to list (Default: active only)",
    },
    "choice_list_active": {"tr": "🟢 Aktif Alarmlar", "en": "🟢 Active Alerts"},
    "choice_list_triggered": {"tr": "⚡ Tetiklenmiş Alarmlar", "en": "⚡ Triggered Alerts"},
    "choice_list_all": {"tr": "📋 Tüm Alarmlar", "en": "📋 All Alerts"},
    "cmd_clear": {
        "tr": "Geçmiş veya tüm alarmlarınızı topluca temizler",
        "en": "Clear your triggered alerts, or all of them, at once",
    },
    "cmd_clear_scope": {
        "tr": "Temizlenecek alarm türü (Varsayılan: Sadece tetiklenmişler)",
        "en": "Which alerts to clear (Default: triggered only)",
    },
    "choice_clear_triggered": {"tr": "⚡ Sadece Tetiklenmiş Alarmları Temizle", "en": "⚡ Clear Triggered Alerts Only"},
    "choice_clear_active": {"tr": "🟢 Sadece Aktif Alarmları İptal Et", "en": "🟢 Cancel Active Alerts Only"},
    "choice_clear_all": {
        "tr": "💥 TÜM Alarmlarımı Temizle (Aktif + Tetiklenmiş)",
        "en": "💥 Clear ALL My Alerts (Active + Triggered)",
    },
    "cmd_delete": {"tr": "Belirli bir alarmı ID ile iptal eder", "en": "Cancel one alert by its ID"},
    "cmd_delete_id": {"tr": "İptal edilecek alarm ID'si (Örn: 5)", "en": "ID of the alert to cancel (e.g. 5)"},
    "cmd_price": {"tr": "Herhangi bir sembolün güncel fiyatını sorgular", "en": "Show the current price of any symbol"},
    "cmd_price_symbol": {
        "tr": "Sorgulanacak sembol (Örn: BTC, ETH, THYAO, GOLD, NASDAQ, DJI, USDTRY)",
        "en": "Symbol to look up (e.g. BTC, ETH, AAPL, GOLD, NASDAQ, DJI, EURUSD)",
    },
    "cmd_watchlist_show": {
        "tr": "Kişisel takip listenizdeki tüm varlıkların anlık fiyatlarını gösterir",
        "en": "Show the current prices of everything on your watchlist",
    },
    "cmd_watchlist_add": {"tr": "Takip listenize yeni bir sembol ekler", "en": "Add a symbol to your watchlist"},
    "cmd_watchlist_add_symbol": {
        "tr": "Takip listesine eklenecek sembol (Örn: BTC, ETH, THYAO, GOLD)",
        "en": "Symbol to add (e.g. BTC, ETH, AAPL, GOLD)",
    },
    "cmd_watchlist_remove": {"tr": "Takip listenizden bir sembolü kaldırır", "en": "Remove a symbol from your watchlist"},
    "cmd_watchlist_remove_symbol": {"tr": "Kaldırılacak sembol", "en": "Symbol to remove"},
    "cmd_help": {
        "tr": "Bot özellikleri, komutlar ve sembol kullanım rehberi",
        "en": "Guide to the bot's features, commands and symbols",
    },
    "cmd_stats": {
        "tr": "Sistem durumu, gecikme süresi, aktif alarm sayıları ve istatistikler",
        "en": "System status, latency, alert counts and statistics",
    },
}
