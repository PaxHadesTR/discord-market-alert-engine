# Security Policy

## Supported versions

Only the latest version on the `main` branch receives security fixes.

## Reporting a vulnerability

Please **do not** open a public issue for security problems.

Report them privately through GitHub: go to the repository's **Security** tab and click **Report a vulnerability** ([direct link](https://github.com/PaxHadesTR/discord-market-alert-engine/security/advisories/new)).

Please include:
- a description of the issue and its impact,
- steps to reproduce (or a proof of concept),
- the affected file/endpoint and your deployment type (Docker Compose, Coolify, local).

You can expect an initial response within a few days. Once a fix is available, the issue will be disclosed in a GitHub Security Advisory with credit to the reporter (unless you prefer to stay anonymous).

## Hardening tips for self-hosters

- Keep `DISCORD_BOT_TOKEN` and `WEBHOOK_SECRET` only in `.env` / your platform's secret store; never commit them.
- Use a long, random `WEBHOOK_SECRET` if you enable TradingView webhooks. If it is empty or a placeholder, the webhook endpoint stays closed.
- Expose the service through HTTPS (e.g. Coolify's reverse proxy) if you receive webhooks from the internet.
- The optional `autoheal` sidecar mounts the Docker socket; only enable the `proxy` profile if you need it.
