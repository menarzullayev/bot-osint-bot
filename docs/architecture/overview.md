# Architecture overview

## Processes

| Process | Entry point | Serves | Probes (loopback) |
|---|---|---|---|
| Userbot listener | `runtime/userbot_listener.py` (started by `run_all`) | Saved Messages commands, story monitor loop | `PROBE_PORT_LISTENER` (9101) |
| API | `presentation/api/server.py` (uvicorn, started by `run_all`) | Web App: `/api/search`, `/api/story-monitor/*`, public `/health` | `PROBE_PORT_API` (9100) |
| Bot | `presentation/bot/app.py` (run separately) | `/start`, `/buy`, payments | none (kurigram bot) |
| Research CLI | `modules/research/cli.py` | operator lookups from the terminal | none |

`runtime/run_all.py` runs the migrations once, starts the listener (the only Telegram user session), waits three seconds, then starts the API.

## Layers

```
presentation/   bot handlers, FastAPI routes         (thin: parse, call, format)
runtime/        process assembly                      (start order, signals)
modules/<feature>/
  application/  use cases: pricing, story sync, dumper, extractor
  domain/       pure rules: story commands, target parsing
  infrastructure/ repositories (SQLAlchemy), session pool (kurigram clients)
infrastructure/ settings, database engine and models, migrations,
                observability (logs, Sentry, metrics, probes), startup checks
i18n/           Fluent texts
```

`domain` and `application` must not import `presentation` or `runtime`.

## Data

- One database, reached through `DATABASE_URL` (PostgreSQL 18, MySQL 8.4 or SQLite).
- Tables: `users`, `sessions` (kurigram session strings, secret), `search_history`, `dumped_media`, `monitoring_tasks`, `story_targets`, `story_monitor_state`, `story_events`, `sync_requests`.
- Timestamps are naive local time (`infrastructure/clock.py`), stored in `DateTime` columns.
- The story monitor reads `story_targets`, writes `story_monitor_state` and `story_events`, and reads `sync_requests` to run a sync on demand.

## Telegram access

- One userbot session (listener) does all story work; the API borrows a session from the pool for `/api/search`.
- The bot and the API use kurigram (MTProto); no other Telegram library is used.

## Observability

- Structured JSON logs on stdout; no tokens, session strings or message texts in logs.
- Prometheus metrics per process: `osint_search_requests_total{outcome}`, `osint_story_sync_runs_total{result}`, `osint_stories_sent_total`, `osint_last_telegram_success_timestamp_seconds`.
- Sentry only when `SENTRY_DSN` is set.
