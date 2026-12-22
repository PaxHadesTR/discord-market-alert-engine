# Autonomous Market Price Alert & Discord Bot Engine

[🇹🇷 Türkçe Dokümantasyon](README.tr.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg)](https://fastapi.tiangolo.com/)
[![CI](https://github.com/PaxHadesTR/discord-market-alert-engine/actions/workflows/ci.yml/badge.svg)](https://github.com/PaxHadesTR/discord-market-alert-engine/actions/workflows/ci.yml)

An independent, self-hosted alternative to TradingView alerts: a high-performance price monitoring and notification service that runs 24/7 on your own infrastructure.

Run your own alert service on **Coolify** or Docker. Set alerts for **Crypto (Binance)**, **Borsa Istanbul (BIST)**, **US Equities**, **Forex** and **Commodities (Gold/Silver/Oil)** directly from **Discord** with Slash Commands, or route your **TradingView Webhooks** straight into Discord.

---

## 📸 Screenshots

<p align="center">
  <img src="docs/images/alert-triggered.webp" alt="Triggered price alert in Discord with Re-arm and Dismiss buttons" width="520">
  <br>
  <em>A triggered alert with the "Re-arm" and "Dismiss" buttons</em>
</p>

<!-- Screenshot placeholder: /alert set — creating an alert (suggested file: docs/images/alert-set.gif)
<p align="center"><img src="docs/images/alert-set.gif" alt="Creating an alert with /alert set" width="600"></p>
-->

<!-- Screenshot placeholder: /watchlist show — watchlist overview (suggested file: docs/images/watchlist-show.png)
<p align="center"><img src="docs/images/watchlist-show.png" alt="/watchlist show" width="600"></p>
-->

<!-- Screenshot placeholder: triggered alert and the "🔄 Re-arm" modal (suggested file: docs/images/rearm-modal.gif)
<p align="center"><img src="docs/images/rearm-modal.gif" alt="Triggered alert and Re-arm modal" width="600"></p>
-->


---

## 🌟 Key Features

1. **Unlimited Alerts on Your Own Server**
   - The number of alerts is limited only by your own quota settings; create and track them on your own infrastructure.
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
| `/alert set <symbol> <target_price> [note] [dm]` | Creates a price alert (accepts a price or a percentage) | `/alert set symbol:BTC target_price:+5% note:Resistance dm:True` |
| `/alert list [status]` | Lists your alerts with live price and remaining % distance | `/alert list status:Active Alerts` |
| `/alert clear [scope]` | Clears your triggered or all alerts at once | `/alert clear scope:Clear Triggered Alerts Only` |
| `/alert delete <alert_id>` | Cancels a specific alert by ID | `/alert delete alert_id:4` |
| `/price <symbol>` | Current price lookup (with autocomplete) | `/price symbol:GOLD` or `/price symbol:THYAO` |
| `/watchlist show` | Shows live prices for everything on your watchlist | `/watchlist show` |
| `/watchlist add <symbol>` | Adds a symbol to your watchlist | `/watchlist add symbol:SOL` |
| `/watchlist remove <symbol>`| Removes a symbol from your watchlist | `/watchlist remove symbol:SOL` |
| `/help` | Interactive help guide with dropdown menus | `/help` |
| `/stats` | Latency (ping), uptime and alert statistics | `/stats` |

> **Language:** the bot speaks English and Turkish. Each user gets Turkish if their Discord app is set to Turkish, and English otherwise. A triggered alert uses the language it was created in. Set `BOT_LANGUAGE=en` or `BOT_LANGUAGE=tr` to use one language for everyone.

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

This starts only the bot container. The optional proxy sidecars (see [Network Resilience](#4-network-resilience--dual-proxy-failover-spoofdpi--cloudflare-warp)) start only with `--profile proxy`.

On Coolify, create the app from this repository and paste the variables below into **Environment Variables**.

### 3. Environment Variables (.env)
The **only required variable is `DISCORD_BOT_TOKEN`**. Paste this block into Coolify **Environment Variables** (or `.env`) and fill in your token:

```env
# === REQUIRED (replace with your own bot token) ===
DISCORD_BOT_TOKEN=your_bot_token_here

# === PROXY & CONNECTION RESILIENCE (optional — see "Network Resilience & Dual Proxy Failover") ===
# On an unrestricted network leave DISCORD_PROXY empty.
# With the proxy sidecars: SpoofDPI (tunnel-less) primary + Cloudflare WARP backup:
# DISCORD_PROXY=http://spoof-dpi:8080,http://warp:1080
DISCORD_PROXY=
# Set 'false' where direct connections fail (avoids pointless direct SSL attempts).
# Keep 'true' on unrestricted networks to fall back to a direct connection if the proxy dies.
DISCORD_PROXY_FALLBACK_DIRECT=true
DISCORD_PROXY_FAILOVER_THRESHOLD=2

# === LANGUAGE ===
# auto = each user's Discord language (Turkish or English); tr / en = one language for everyone
BOT_LANGUAGE=auto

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
| `DISCORD_PROXY` | Optional | Outbound proxy (comma-separated list for failover) | `http://spoof-dpi:8080,http://warp:1080` *(restricted network)* / empty *(unrestricted)* |
| `DISCORD_PROXY_FALLBACK_DIRECT` | Optional | Try a direct connection when the proxy returns 503? | `false` *(restricted network)* / `true` *(unrestricted)* |
| `DISCORD_PROXY_FAILOVER_THRESHOLD` | Optional | Consecutive proxy errors before failover/fallback | `2` |
| `BOT_LANGUAGE` | Optional | Bot language: `auto` (each user's Discord language), `tr` or `en` | `auto` |
| `MAX_ACTIVE_ALERTS` / `MAX_USER_ACTIVE_ALERTS` | Optional | System-wide and per-user active alert quota | `100` / `25` |
| `ALERT_EXPIRY_DAYS` | Optional | Auto-cleanup age for untriggered alerts | `180` |
| `YAHOO_POLL_INTERVAL_SECONDS` / `CACHE_TTL_SECONDS` | Optional | Stock/commodity/forex polling interval and cache freshness (s) | `20.0` / `20.0` |
| `SQLITE_DB_PATH` | Optional | Persistent database path (must match the `/app/data` volume) | `/app/data/alerts.db` |
| `DISCORD_ALERT_CHANNEL_ID` | **Optional** | Fixed notification channel (if empty, uses the channel where `/alert set` was run) | *(can be empty)* |
| `WEBHOOK_SECRET` | **Optional** | Only for TradingView webhooks (if empty, the webhook stays locked and the bot works normally) | *(not needed without webhooks)* |
| `DISCORD_WEBHOOK_URL` | **Optional** | Forward TradingView webhooks directly to a Discord webhook URL | *(can be empty)* |

### 4. Network Resilience & Dual Proxy Failover (SpoofDPI + Cloudflare WARP)

> **Optional configuration.** You only need this if the network your server runs on restricts connections to `discord.com`, or if you see DPI-related SSL connection errors (e.g. `SSLCertVerificationError`). On an unrestricted network leave `DISCORD_PROXY` empty and skip this section.

The bot supports an ordered failover list of outbound proxies for its Discord connection. The recommended setup is a free, VPN-less **dual-proxy failover** (`SpoofDPI` primary + `Cloudflare WARP` backup + `Autoheal`):
- **Primary (`spoof-dpi`):** no VPN/UDP tunnel (~10 MB RAM, low latency, no tunnel drops). It fragments the TLS `ClientHello` packet to avoid DPI-related connection resets.
- **Backup (`warp` + `autoheal`):** if the primary proxy starts failing, the bot switches to `http://warp:1080` **within 5 seconds**; `autoheal` restarts the `warp` container if it hangs.

#### With Coolify
On your server's terminal (or inside WSL), start the `spoof-dpi`, hardened `warp` and `autoheal` containers on the `coolify` network:
```bash
# 1) Primary: SpoofDPI (tunnel-less HTTP proxy)
docker rm -f spoof-dpi
docker run -d \
  --name spoof-dpi \
  --restart always \
  --network coolify \
  --dns 1.1.1.1 \
  --dns 8.8.8.8 \
  ghcr.io/unmedius/spoof-dpi:latest

# 2) Backup: hardened Cloudflare WARP proxy (labelled for autoheal)
docker rm -f warp
docker run -d \
  --name warp \
  --restart always \
  --network coolify \
  --label autoheal=true \
  --device-cgroup-rule='c 10:200 rwm' \
  --cap-add NET_ADMIN \
  --cap-add MKNOD \
  --cap-add AUDIT_WRITE \
  --sysctl net.ipv6.conf.all.disable_ipv6=0 \
  --sysctl net.ipv4.conf.all.src_valid_mark=1 \
  --sysctl net.ipv4.ip_forward=1 \
  --sysctl net.ipv6.conf.all.forwarding=1 \
  --dns 1.1.1.1 \
  --dns 8.8.8.8 \
  -e WARP_SLEEP=8 \
  -e WARP_ENABLE_NAT=1 \
  -v warp_data:/var/lib/cloudflare-warp \
  --health-cmd="curl -fsS --max-time 5 -x http://127.0.0.1:1080 https://cloudflare.com/cdn-cgi/trace | grep -Eq 'warp=(on|plus)'" \
  --health-interval=30s \
  --health-timeout=10s \
  --health-retries=3 \
  --health-start-period=20s \
  caomingjun/warp:latest

# 3) Auto-recovery: restarts the warp container as soon as it turns unhealthy
docker rm -f autoheal
docker run -d \
  --name autoheal \
  --restart always \
  -e AUTOHEAL_CONTAINER_LABEL=autoheal \
  -e AUTOHEAL_INTERVAL=15 \
  -v /var/run/docker.sock:/var/run/docker.sock \
  willfarrell/autoheal:latest
```
*(Optional — to switch the WARP backup to the MASQUE protocol, run after ~10 s: `docker exec warp warp-cli tunnel protocol set MASQUE && docker exec warp warp-cli disconnect && docker exec warp warp-cli connect`)*

Then add these to Coolify **Environment Variables**:
```env
DISCORD_PROXY=http://spoof-dpi:8080,http://warp:1080
DISCORD_PROXY_FALLBACK_DIRECT=false
DISCORD_PROXY_FAILOVER_THRESHOLD=2
```
After you **Restart** the container, the bot connects through `spoof-dpi` first and fails over to `warp` within 5 seconds on any drop/reset.

> **💡 Tip (proxy tests & `503 Service Unavailable` checks):**
> - SpoofDPI test (should return `HTTP/2 200`): `docker exec warp curl -sI --max-time 8 -x http://spoof-dpi:8080 https://discord.com/api/v10/gateway | head -n 1`
> - WARP tunnel test (should print `warp=on` or `warp=plus`): `docker exec warp curl -s --max-time 8 -x http://127.0.0.1:1080 https://cloudflare.com/cdn-cgi/trace | grep warp=`
> - If WARP locks up completely, reset it: `docker rm -f warp && docker volume rm warp_data`, then start it again with the `warp` command above.

#### With Docker Compose
`spoof-dpi`, `warp` and `autoheal` are already defined in the project's `docker-compose.yml` under the optional `proxy` profile. Set these in `.env`:
```env
DISCORD_PROXY=http://spoof-dpi:8080,http://warp:1080
DISCORD_PROXY_FALLBACK_DIRECT=false
```
Then start everything with the profile enabled:
```bash
docker compose --profile proxy up -d --build
```
Once the containers are up, the bot connects to Discord through the dual-proxy failover.

---

## 🧪 Tests

All unit and integration tests:

```bash
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest tests -v
```

The suite runs on every push via [GitHub Actions](https://github.com/PaxHadesTR/discord-market-alert-engine/actions/workflows/ci.yml). It covers authentication, the dual parser, the token-bucket rate limiter, SQLite operations, watchlists, DM notifications, percentage alerts, cache freshness, the extended symbol catalog, hybrid live search, exchange-prefix parsing, SpoofDPI + WARP failover/fallback, market feeds (Binance/Yahoo), bot commands and the trigger engine.

---

## 🤝 Contributing & Security

Bug reports, feature ideas and pull requests are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md). Please report security issues privately as described in [SECURITY.md](SECURITY.md), not in public issues.

---

## 📄 License

This project is open source under the [MIT License](LICENSE).

---

## ⚠️ Disclaimer

- This project is **not affiliated with, endorsed by, or sponsored by TradingView, Binance, Yahoo Finance, Borsa Istanbul (BIST) or Discord**. All trademarks and product names belong to their respective owners.
- The software is intended for personal, self-hosted use and informational purposes only. **It is not investment advice.**
- Price data comes from third-party sources (Binance public API, unofficial Yahoo Finance endpoints). The developer is not responsible for delays, errors or outages in that data, or for any decisions made based on it.
- Each user who runs this software is responsible for complying with the terms of service of the services it connects to (Discord, Binance, Yahoo Finance, TradingView, Cloudflare) and with the laws and regulations that apply where they run it. The optional proxy configuration is provided for network resilience only.
- The software is provided "as is", without warranty of any kind, as stated in the [MIT License](LICENSE).
