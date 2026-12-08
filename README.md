# bot-osint-bot

Telegram OSINT bot. It has three long-running parts and one research CLI:

- **Bot** (`presentation/bot/app.py`): Kurigram bot with `/start`, `/buy` (Telegram Stars) and payments.
- **API** (`presentation/api/server.py`): FastAPI app behind the Web App (`/api/search`, `/api/story-monitor/*`, public `/health`).
- **Userbot listener** (`runtime/userbot_listener.py`): one Telegram user session that reads Saved Messages commands and runs the story monitor.
- **Research CLI** (`modules/research/cli.py`): MTProto lookups with targets as arguments; prints its results to the terminal by design.

`runtime/run_all.py` migrates the database once, then starts the listener and the API.

## Requirements

- Python 3.14 and [uv](https://docs.astral.sh/uv/).
- A database: SQLite (default), PostgreSQL 18, or MySQL 8 / MariaDB (selected by `DATABASE_URL`).
- Telegram API credentials, a bot token and a userbot session file (never committed).

## Quick start

```powershell
uv sync --frozen --all-groups
Copy-Item .env.example .env        # then fill in the real values locally
uv run alembic upgrade head        # or let run_all migrate on start
uv run python src/osint_bot/runtime/run_all.py
```

`start.sh` runs the same entry point on Linux.

## Configuration

All settings are environment variables (pydantic-settings reads `.env`). The full list with placeholders is in [`.env.example`](.env.example).

| Variable | Purpose |
|---|---|
| `API_ID`, `API_HASH`, `BOT_TOKEN`, `DUMP_CHANNEL_ID` | Telegram credentials (required; startup stops without them) |
| `DATABASE_URL` | `sqlite+aiosqlite:///…`, `postgresql+asyncpg://…` or `mysql+asyncmy://…` |
| `USERBOT_SESSION_PATH` | Userbot session file (outside git) |
| `TOPIC_GROUP_CHAT_ID`, `STORY_UPLOAD_ENABLED`, `STORY_POLL_INTERVAL_SEC` | Story monitor |
| `SENTRY_DSN`, `ENVIRONMENT`, `LOG_LEVEL` | Errors and logs |
| `PROBE_PORT_API`, `PROBE_PORT_LISTENER` | Loopback probe ports (default 9100, 9101) |

Production secrets are stored as sops + age encrypted files named `*.enc.env` (rules in [`.sops.yaml`](.sops.yaml)); they are decrypted at deploy time, never committed in clear text.

## Languages

User-facing texts live in Fluent files: `src/osint_bot/i18n/locales/{uz,ru,en}/bot.ftl`. Uzbek is the default, then Russian, then English. A test checks that every key exists in all three languages and that every key used in code is defined.

## Observability

- Logs are JSON (structlog) on stdout.
- Probes are served on `127.0.0.1` only: `/health`, `/ready` and `/metrics` on the probe port of each process. The public API exposes `/health` only.
- Metrics carry no user or chat identifiers.

## Development

```powershell
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run pytest -q
uv build
```

The database tests read `DATABASE_URL`. Without it they use a temporary SQLite file. CI runs them against PostgreSQL 18, MySQL 8.4 and SQLite (`db-matrix`) and runs the Alembic round trip.

## Documentation

- [AGENTS.md](AGENTS.md): rules for coding agents and contributors.
- [CONTRIBUTING.md](CONTRIBUTING.md): branches, commits, reviews.
- [docs/architecture/overview.md](docs/architecture/overview.md): layers and runtime.
- [docs/adr/](docs/adr/): decisions.
- [docs/runbooks/operations.md](docs/runbooks/operations.md): deploy, migrations, probes, rollback.
- [SECURITY.md](SECURITY.md): how to report a vulnerability and how secrets are handled.
- [CHANGELOG.md](CHANGELOG.md): user-visible changes.

## License

All rights reserved. See [LICENSE](LICENSE).
