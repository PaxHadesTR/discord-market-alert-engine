# Contributing

Thanks for your interest in improving this project! Issues and pull requests are welcome in English or Turkish (Türkçe de yazabilirsiniz).

## Reporting bugs & requesting features

- Search [existing issues](https://github.com/PaxHadesTR/discord-market-alert-engine/issues) first.
- Use the issue templates. For bugs, include how you run the bot (Docker Compose / Coolify / local), relevant log lines and the symbol or command that failed.
- **Never paste your `DISCORD_BOT_TOKEN`, `WEBHOOK_SECRET` or webhook URLs** into an issue. Redact them from logs.
- Security problems: see [SECURITY.md](SECURITY.md) instead of opening a public issue.

## Development setup

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env   # set DISCORD_BOT_TOKEN to a test bot's token
python -m pytest tests -v
uvicorn app.main:app --reload
```

Use a separate test bot and a private test server while developing.

## Pull requests

1. Fork the repository and create a branch from `main`.
2. Keep changes focused; one feature or fix per pull request.
3. Add or update tests in `tests/` for any behaviour change. `python -m pytest tests` must pass (CI runs it on every push).
4. Update `README.md` **and** `README.tr.md` if you change commands, environment variables or setup steps.
5. Describe what changed and why in the pull request.

## Bot texts

Every text shown to Discord users lives in `app/i18n.py` in both Turkish and English. If you write only one of the languages, say so in the pull request and we will help with the other.

## Adding symbols

Symbol aliases live in `app/market_data/symbol_catalog.py` and `app/market_data/symbols.py`. Please verify that a new symbol actually returns a price from Binance or Yahoo Finance before adding it.

By contributing, you agree that your contributions are licensed under the [MIT License](LICENSE).
