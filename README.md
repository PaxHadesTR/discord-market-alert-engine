# Autonomous Market Price Alert & Discord Bot Engine

🌐 **Language / Dil:** 🇬🇧 English | [🇹🇷 Türkçe](README.tr.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg)](https://fastapi.tiangolo.com/)
[![Tests](https://img.shields.io/badge/tests-150%20passed-brightgreen.svg)](tests/)

A high-performance, self-hosted price monitoring and notification service that gets around TradingView's free-plan alert limit and runs 24/7 on your own infrastructure.

Run your own alert service on **Coolify** or Docker. Set alerts for **Crypto (Binance)**, **Borsa Istanbul (BIST)**, **US Equities**, **Forex** and **Commodities (Gold/Silver/Oil)** directly from **Discord** with Slash Commands, or route your **TradingView Webhooks** straight into Discord.

---

## 📸 Screenshots

<!--
Put the images in docs/images/ and remove the comment markers around this block.
Suggested: alert-set.gif (creating an alert), alert-triggered.png (triggered alert + buttons), alert-list.png (/alert list), price.png (/price)

<p align="center">
  <img src="docs/images/alert-set.gif" alt="Creating an alert with /alert set" width="600">
</p>

| Triggered alert | Alert list |
| :---: | :---: |
| ![Triggered alert](docs/images/alert-triggered.png) | ![Alert list](docs/images/alert-list.png) |
-->

*Screenshots coming soon.*

---

## 🌟 Key Features

1. **No More TradingView Plan Limits**
   - Create and track an unlimited number of alerts on your own server instead of being capped by the free TradingView plan.
2. **Hybrid Real-Time Market Feeds**
   - **Binance WebSocket stream (`!miniTicker@arr`)**: millisecond-level live prices for every crypto pair (no API key required).
   - **Async Yahoo Finance poller**: 20-second live polling for non-crypto assets (BIST `.IS`, US stocks, forex `=X`, gold/oil futures `GC=F`, `BZ=F`, indices).
   - **In-memory freshness cache (20s TTL)**: prevents stale prices from being shown on price queries.
3. **Rich Discord Slash Commands**
   - `/alert set`: alert on a target price or a **percentage move** (`+5%`, `-3%`, `150,5`, `70k`). Direction (`ABOVE` / `BELOW`) is detected automatically.
   - `/alert list`: live prices, percentage distance to target, and a dropdown for one-click deletion.
   - `/alert clear`: clear triggered or all alerts with one command.
   - `/alert delete`: cancel an alert by ID.
   - `/price`: current market price of any asset.
   - `/watchlist show`: live values of your personal watchlist on one screen.
   - `/watchlist add` & `/watchlist remove`: manage your watchlist.
   - `/help`: interactive help menu by category (General Guide, Commands, Symbols, TradingView Setup).
   - `/stats`: bot latency (ping), uptime, active alerts and market feed health.
4. **Interactive Buttons & Modals**
   - Triggered alerts come with **"🔄 Re-arm"** and **"🗑 Dismiss"** buttons.
   - "Re-arm" opens a Discord modal where you enter a new target price or percentage and the alert is updated instantly.
5. **Per-User & System Quotas**
   - System-wide (`MAX_ACTIVE_ALERTS=100`) and per-user (`MAX_USER_ACTIVE_ALERTS=25`) quotas protect server resources.
   - Automatic expiry cleanup for forgotten alerts (`ALERT_EXPIRY_DAYS=180`).
6. **Flexible TradingView Webhook Bridge**
   - Receives TradingView Pine Script / alert messages on `/webhook/{token}`.
   - If `DISCORD_WEBHOOK_URL` is not set, TradingView signals are delivered to the target channel through the running Discord bot.
7. **Durable SQLite Storage**
   - `aiosqlite` in WAL mode (`alerts.db`) — persistent storage that survives container updates.

---

## 🎮 Discord Bot Commands

| Command | Description | Example |
| :--- | :--- | :--- |
| `/alert set <symbol> <target> [note] [dm]` | Creates a price alert (accepts a price or a percentage) | `/alert set symbol:BTC target_price:+5% note:Resistance dm:True` |
| `/alert list [status]` | Lists your alerts with live price and remaining % distance | `/alert list status:Aktif Alarmlar` |
| `/alert clear [scope]` | Clears your triggered or all alerts at once | `/alert clear scope:Sadece Tetiklenmiş Alarmları Temizle` |
| `/alert delete <alert_id>` | Cancels a specific alert by ID | `/alert delete alert_id:4` |
| `/price <symbol>` | Current price lookup (with autocomplete) | `/price symbol:GOLD` or `/price symbol:THYAO` |
| `/watchlist show` | Shows live prices for everything on your watchlist | `/watchlist show` |
| `/watchlist add <symbol>` | Adds a symbol to your watchlist | `/watchlist add symbol:SOL` |
| `/watchlist remove <symbol>`| Removes a symbol from your watchlist | `/watchlist remove symbol:SOL` |
| `/help` | Interactive help guide with dropdown menus | `/help` |
| `/stats` | Latency (ping), uptime and alert statistics | `/stats` |

> The bot's in-Discord texts (option names, menus, messages) are in Turkish.

---

## 📈 Supported Symbols & Formats

A user-friendly symbol parser (`symbols.py` & `symbol_catalog.py`) and a hybrid Discord autocomplete engine with **775+ built-in suggestions plus live Binance / Yahoo Finance search**:

* **🪙 Crypto (Binance Spot + Yahoo Finance):** `BTC`, `ETH`, `SOL`, `HYPE`, `PEPE`, `SUI`, `AVAX`, `DOGE`, `XRP`, `RENDER`, `TAO`, `NEAR`, `PAXG`, `XAUT`, `PUMP`, `ARB`, `OP`, `TIA`, `INJ`, `TON`, `KAS`, `XMR`, etc. (320+ verified aliases, and all 500+ Binance USDT pairs are supported live).
* **🇺🇸 US & Global Stocks + ETFs (390+ verified assets):**
  * **Tech, Semiconductors, AI & Space:** `NVDA`, `MU` (Micron), `SPCX` (SpaceX), `AAPL`, `TSLA`, `MSFT`, `AMZN`, `GOOGL`, `META`, `AVGO`, `AMD`, `INTC`, `TSM`, `ASML`, `ARM`, `PLTR`, `ORCL`, `CRWD`, `SNDK`, `NBIS`, `CRWV`, `RKLB`, `ASTS`, `OKLO`, `IONQ`, `QBTS`, `RGTI`, `COIN`, `MSTR`, `CRCL`, `HOOD`
  * **ETFs:** `SPY`, `VOO`, `QQQ`, `TQQQ`, `SQQQ`, `SMH`, `SOXX`, `SOXL`, `SOXS`, `SPCH`, `SSPC`, `MUU`, `IBIT`, `FBTC`, `ETHA`, `GLD`, `SLV`, `TLT`, `SHLD`, `ITA`, `ARKX`, `URA`, `TUR`
  * **European & Asian large caps:** `RHM.DE`, `SIE.DE`, `MC.PA`, `AIR.PA`, `ASML.AS`, `NOVO-B.CO`, `HSBA.L`, `7203.T`, `0700.HK`, `9988.HK`, `BABA`, `PDD`, `NIO`, `BYDDY`
* **🇹🇷 Borsa Istanbul (570+ verified BIST stocks):** `THYAO`, `ASELS`, `GARAN`, `EREGL`, `SISE`, `KCHOL`, `TUPRS`, `DOAS`, `ASTOR`, `TRALT` (`KOZAL`), `TRMET` (`KOZAA`), `QNBTR` (`QNBFB`), `REEDR`, `MIATK`, `EUPWR`, `CCOLA`, `MAVI`, `BIMAS`, `SDTTR`, `ALTNY`, etc. (No `.IS` suffix needed; old tickers are redirected to their new codes automatically.)
* **🏆 Commodities (75+ English/Turkish mappings):**
  * `GOLD`/`ALTIN` (`GC=F`), `MGC`, `SILVER`/`GUMUS` (`SI=F`), `PLATINUM`/`PLATIN` (`PL=F`), `PALLADIUM` (`PA=F`), `COPPER`/`BAKIR` (`HG=F`), `ALUMINUM` (`ALI=F`)
  * `BRENT` (`BZ=F`), `OIL`/`WTI` (`CL=F`), `NATGAS`/`DOGALGAZ` (`NG=F`), `GASOLINE`/`BENZIN` (`RB=F`), `HEATINGOIL` (`HO=F`)
  * `WHEAT`/`BUGDAY`, `CORN`/`MISIR`, `SOYBEAN`, `COFFEE`/`KAHVE`, `SUGAR`/`SEKER`, `COTTON`/`PAMUK`, `COCOA`/`KAKAO`, `LUMBER`/`KERESTE`, `ORANGEJUICE`/`PORTAKAL`, `OATS`, `RICE`, `LIVECATTLE`
* **🌐 World & BIST Indices + Bond Yields/Futures (150+ mappings):**
  * `NASDAQ` (`^NDX`), `NQ`/`MNQ`, `SP500`/`SPX` (`^GSPC`), `ES`/`MES`, `DJI`/`US30` (`^DJI`), `YM`, `RUSSELL` (`^RUT`), `RTY`, `SOX` (`^SOX` semiconductor index)
  * `DAX`/`GER40`, `FTSE`/`UK100`, `CAC40`, `EUROSTOXX`, `IBEX`, `FTSEMIB`, `AEX`, `SMI`, `NIKKEI`, `HANGSENG`, `KOSPI`, `TWII`, `NIFTY`, `ASX200`, `BOVESPA`
  * `DXY` (Dollar Index), `VIX` (volatility index), `US10Y`, `US30Y`, `US05Y`, `US02Y`, `ZN`, `ZB`
  * `XU100`, `XU050`, `XU030`, `XUTUM`, `XBANK`, `XUSIN`, `XUMAL`, `XUHIZ`, `XULAS`, `XK100`, `XK030`, `XUTEK`, `XBLSM`
* **💱 Forex (84+ verified pairs):** `USDTRY`, `EURTRY`, `GBPTRY`, `CHFTRY`, `AEDTRY`, `EURUSD`, `GBPUSD`, `USDJPY`, `EURPLN`, `USDSAR`, etc. (Slash notation like `USD/TRY` also works.)
* **🔀 Exchange prefixes & live global search:** Use an exchange prefix for ambiguous symbols (`BIST:LINK`, `NASDAQ:DASH`, `NYSE:AR`, `BINANCE:S`, `XETR:RHM`). When you type a stock/ETF that is not in the built-in list, Discord autocomplete searches Yahoo Finance live.

---

## 🔔 TradingView Webhook Setup

To send signals from your TradingView charts or Pine Script strategies to the bot:

1. **Webhook URL:**
   ```text
   https://your-coolify-domain.com/webhook/YOUR_SECRET_TOKEN
   ```
2. **Alert message (JSON):**
   ```json
   {
     "ticker": "{{ticker}}",
     "action": "{{strategy.order.action}}",
     "price": {{close}},
     "strategy": "Trend Follow 15m",
     "timeframe": "{{interval}}",
     "message": "Crossover signal confirmed!"
   }
   ```
3. **Plain-text format:**
   You can also just write `BTCUSDT BUY 68500 Resistance breakout` as the TradingView alert message.

---

## 🚀 Deploying with Coolify & Docker

### 1. Get a Discord Bot Token
1. Go to the [Discord Developer Portal](https://discord.com/developers/applications).
2. **New Application** → **Bot** tab *(the bot uses only Slash Commands and `discord.Intents.default()`, so no Privileged Gateway Intents are needed)*.
3. Click **Reset Token** and copy your bot token (`DISCORD_BOT_TOKEN`).
4. Under **OAuth2 → URL Generator**, select `bot` and `applications.commands`. Grant `Send Messages`, `Embed Links`, `Attach Files`, `Read Message History`.
5. Invite the bot to your server with the generated link.

### 2. Run it

With Docker Compose:
```bash
cp .env.example .env   # then set DISCORD_BOT_TOKEN
docker compose up -d --build
```

On Coolify, create the app from this repository and paste the variables below into **Environment Variables**.

### 3. Environment Variables (.env)
The **only required variable is `DISCORD_BOT_TOKEN`**. Paste this block into Coolify **Environment Variables** (or `.env`) and fill in your token:

```env
# === REQUIRED (replace with your own bot token) ===
DISCORD_BOT_TOKEN=your_bot_token_here

# === PROXY & CONNECTION RESILIENCE (only needed where Discord is blocked, e.g. Turkey) ===
# On an unrestricted EU/US VPS leave DISCORD_PROXY empty.
# Primary SpoofDPI (tunnel-less) + Cloudflare WARP backup with automatic failover:
DISCORD_PROXY=http://spoof-dpi:8080,http://warp:1080
# 'false' recommended in Turkey (avoids pointless blocked direct SSL attempts).
# On unrestricted VPSes set 'true' to fall back to a direct connection if the proxy dies.
DISCORD_PROXY_FALLBACK_DIRECT=false
DISCORD_PROXY_FAILOVER_THRESHOLD=2

# === SYSTEM, QUOTAS & PERFORMANCE (sensible defaults) ===
MAX_ACTIVE_ALERTS=100
MAX_USER_ACTIVE_ALERTS=25
ALERT_EXPIRY_DAYS=180
YAHOO_POLL_INTERVAL_SECONDS=20.0
CACHE_TTL_SECONDS=20.0
RATE_LIMIT_PER_SECOND=2.0
MAX_QUEUE_CAPACITY=500
HTTP_TIMEOUT_SECONDS=10.0
SQLITE_DB_PATH=/app/data/alerts.db
LOG_LEVEL=INFO

# === OPTIONAL (omit if unused) ===
# Send all alerts to one fixed channel; if empty, alerts go to the channel where they were created:
# DISCORD_ALERT_CHANNEL_ID=channel_id_for_alerts
# Only needed for TradingView webhooks (/webhook/...). If empty the bot runs normally
# and the webhook endpoint stays closed (fail-closed):
# WEBHOOK_SECRET=a_strong_secret_or_token
# DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/id/token
```

| Variable | Required? | Purpose | Recommended |
| :--- | :--- | :--- | :--- |
| `DISCORD_BOT_TOKEN` | **Required** | Discord bot login token | *(your bot token)* |
| `DISCORD_PROXY` | Recommended in Turkey | Outbound proxy (comma-separated list for failover) | `http://spoof-dpi:8080,http://warp:1080` *(TR)* / empty *(EU/US)* |
| `DISCORD_PROXY_FALLBACK_DIRECT` | Optional | Try a direct connection when the proxy returns 503? | `false` *(TR)* / `true` *(EU/US)* |
| `DISCORD_PROXY_FAILOVER_THRESHOLD` | Optional | Consecutive proxy errors before failover/fallback | `2` |
| `MAX_ACTIVE_ALERTS` / `MAX_USER_ACTIVE_ALERTS` | Optional | System-wide and per-user active alert quota | `100` / `25` |
| `ALERT_EXPIRY_DAYS` | Optional | Auto-cleanup age for untriggered alerts | `180` |
| `YAHOO_POLL_INTERVAL_SECONDS` / `CACHE_TTL_SECONDS` | Optional | Stock/commodity/forex polling interval and cache freshness (s) | `20.0` / `20.0` |
| `SQLITE_DB_PATH` | Optional | Persistent database path (must match the `/app/data` volume) | `/app/data/alerts.db` |
| `DISCORD_ALERT_CHANNEL_ID` | **Optional** | Fixed notification channel (if empty, uses the channel where `/alert set` was run) | *(can be empty)* |
| `WEBHOOK_SECRET` | **Optional** | Only for TradingView webhooks (if empty, the webhook stays locked and the bot works normally) | *(not needed without webhooks)* |
| `DISCORD_WEBHOOK_URL` | **Optional** | Forward TradingView webhooks directly to a Discord webhook URL | *(can be empty)* |

---

## 🛡️ Running Where Discord Is Blocked (e.g. Turkey)

In Turkey, Discord is blocked by ISPs using DPI, so connecting to `discord.com` from a Turkey-based server (or a local WSL/Docker setup) fails with `SSLCertVerificationError`.

The project ships a free, VPN-less **dual-proxy failover** setup: **`SpoofDPI` (primary) + `Cloudflare WARP` (backup) + `Autoheal`**.

- **Primary (`spoof-dpi`):** no VPN/UDP tunnel (~10 MB RAM, low latency, no tunnel drops). It only fragments the TLS `ClientHello` packet to get past SNI/DPI filtering.
- **Backup (`warp` + `autoheal`):** if `spoof-dpi` starts failing, the bot switches to `http://warp:1080` **within 5 seconds**; `autoheal` restarts the `warp` container if it hangs.

With **Docker Compose**, all three services are already defined in `docker-compose.yml` — `docker compose up -d --build` is enough.

With **Coolify**, start the containers on the `coolify` network and set `DISCORD_PROXY=http://spoof-dpi:8080,http://warp:1080`. The full commands and troubleshooting tips are in the [Turkish README](README.tr.md) (first section).

---

## 🧪 Tests

All unit and integration tests:

```bash
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest tests -v
```

```text
======================== 150 passed ========================
```

Covers authentication, the dual parser, the token-bucket rate limiter, SQLite operations, watchlists, DM notifications, percentage alerts, cache freshness, the extended symbol catalog, hybrid live search, exchange-prefix parsing, SpoofDPI + WARP failover/fallback, market feeds (Binance/Yahoo), bot commands and the trigger engine.

---

## 📄 License

This project is open source under the [MIT License](LICENSE).
