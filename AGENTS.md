# AGENTS.md

Guidance for coding agents and contributors working in this repository.

## Layout

The package is `src/osint_bot` in the L3 layout (decision 0007.3):

- `modules/<feature>/{domain,application,infrastructure}/`: `billing`, `osint`, `stories`, `research`.
- `presentation/`: the bot (`bot/`) and the API (`api/`). Thin: no business rules.
- `runtime/`: entry points (`run_all.py`, `userbot_listener.py`).
- `infrastructure/`: settings (`config.py`), database (`database/`), logging, metrics and probes (`observability.py`), sessions.
- `i18n/`: Fluent texts (`locales/{uz,ru,en}/bot.ftl`).

Migrations are in `src/osint_bot/infrastructure/database/migrations/`; the Alembic config is `alembic.ini` at the root.

## Commands

```bash
uv sync --frozen --all-groups
uv run ruff format --check . && uv run ruff check .
uv run mypy          # strict, python 3.14
uv run pytest -q     # DATABASE_URL selects the engine; default is a temporary SQLite file
uv build
uv run alembic upgrade head
```

## Rules

- Never commit secrets, `.env` files, session files, databases or logs. Use `.env.example` for placeholders; real secrets are sops + age encrypted `*.enc.env` files.
- Telegram ids, phone numbers and message texts are personal data: never in logs, metrics labels or tests (test ids are the owner's own).
- SQL must stay portable across PostgreSQL, MySQL and SQLite (0008.43): no `ON CONFLICT`, `INSERT OR IGNORE`, `DATE()` or database-specific types. Use SQLAlchemy Core or ORM.
- Schema changes need an Alembic revision that upgrades and downgrades on all three engines.
- Typing: no global `ignore_missing_imports`; per-package overrides only, with a reason.
- Probes (`/health`, `/ready`, `/metrics`) bind to `127.0.0.1`. The public API serves `/health` only.
- User-facing text goes into Fluent in all three languages; add the key to `uz`, `ru` and `en` together.
- Dependency versions follow the central policy (`docs/standards/python-dependencies.md` in the workspace; `python-constraints.txt` in the `.github` repository).
- The CLI keeps `print` for its results (program output); diagnostics go through structlog.
- Do not merge pull requests; the repository owner merges after CI is green.
