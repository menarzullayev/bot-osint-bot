# 0001: Database portability with SQLAlchemy and Alembic

Status: accepted (2026-12-08). Decision 0008.43 and 0008.45 of the workspace rollout.

## Context

The bot used raw `sqlite3` calls and a hand-written `schema.py`. Some servers do not allow PostgreSQL, so the same bot must also run on MySQL/MariaDB and SQLite. The bot had no migrations.

## Decision

- SQLAlchemy 2 async with `asyncpg` (PostgreSQL), `asyncmy` (MySQL) and `aiosqlite` (SQLite). The driver is chosen by `DATABASE_URL`.
- Portable SQL only: no `ON CONFLICT`, no `INSERT OR IGNORE`, no `DATE()`, no database-specific column types. Upserts are a select followed by an insert or an update in one transaction. Date ranges are half-open timestamp comparisons.
- Indexed text columns have a length (MySQL cannot index unbounded `TEXT`). Telegram ids are `BigInteger`.
- Alembic owns the schema. Revision `0001_baseline` writes the existing tables literally, so later model changes do not alter it. Existing databases are stamped, not re-created.
- SQLite migrations run in batch mode (`render_as_batch`).
- The runtime migrates once in `run_all` before it starts any process.

## Consequences

- Every schema change needs a revision and must pass the Alembic round trip on all three engines (CI `db-matrix`).
- A pricing debit is one conditional `UPDATE`, so two concurrent debits cannot overdraw a balance on any engine.
- Repository functions are `async`; callers `await` them.

## Alternatives considered

- Keep raw `sqlite3` and add a PostgreSQL port later: rejected, the standard requires all three engines.
- Use `create_all` at startup instead of migrations: rejected, it cannot change an existing table.

Related: [0002-observability-and-probes.md](0002-observability-and-probes.md).
