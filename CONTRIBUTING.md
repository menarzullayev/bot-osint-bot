# Contributing

## Workflow

1. Branch from `main`: `chore/…`, `feat/…`, `fix/…`, `refactor/…` or `docs/…`.
2. Commit with [Conventional Commits](https://www.conventionalcommits.org/). No AI attribution lines in commits or pull requests.
3. Open a pull request. CI must be green: ruff format and lint, mypy strict, pytest on SQLite, PostgreSQL and MySQL, Alembic round trip, uv build, pip-audit, gitleaks, central version policy and Fluent keys.
4. The repository owner reviews and merges. Do not merge your own pull request.

## Before you open a pull request

```bash
uv sync --frozen --all-groups
uv run ruff format --check . && uv run ruff check .
uv run mypy
uv run pytest -q
git status            # no .env, session, database, log or media files
```

## Changes that need more than code

- A schema change: add an Alembic revision and test it on all three engines.
- A new user-facing text: add it to `uz`, `ru` and `en` in `src/osint_bot/i18n/locales`.
- A new setting: add it to `Settings` and to `.env.example` with a placeholder value.
- A new dependency: use the library the workspace standard names for the need; the version must match the central policy.
