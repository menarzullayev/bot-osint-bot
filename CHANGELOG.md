# Changelog

All notable changes are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added
- Engineering standard 0007: uv lock, ruff strict, mypy strict, pytest with diff coverage, reusable CI caller `@v1.6`.
- Fluent texts in Uzbek, Russian and English for the bot, the API error messages and the Saved Messages replies.
- Structured JSON logs, optional Sentry, Prometheus metrics and loopback-only probes (`/health`, `/ready`, `/metrics`).
- Database support for PostgreSQL, MySQL and SQLite through `DATABASE_URL`, with an Alembic baseline.
- sops + age rules for encrypted secret files and `.env.example` with placeholders.

### Changed
- Settings are read with pydantic-settings; the database path is no longer hard-coded.
- The raw `sqlite3` access is replaced by SQLAlchemy 2 async repositories. Pricing debits are one conditional update.
- `run_all` runs the migrations once before it starts the listener and the API.
- The public API exposes `/health`; the former readiness and metrics endpoints are not on the public port.
- The Saved Messages log line records the command only, not the target.

### Removed
- `infrastructure/database/schema.py` (replaced by Alembic migrations).
- `python-dotenv` as a direct dependency (pydantic-settings reads `.env`).
