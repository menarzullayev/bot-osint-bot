# 0002: Observability and loopback probes

Status: accepted (2026-12-08). Decision 0008.15 and 0008.22 of the workspace rollout.

## Context

The bot is a long-running process with a public web API. Operators need liveness and readiness checks and metrics, but the public port must not expose internal state.

## Decision

- Logs: structlog with a JSON renderer on stdout. Standard-library records go through the same renderer.
- Errors: Sentry, enabled only when `SENTRY_DSN` is set. User information is not collected (`data_collection={"user_info": False}`).
- Metrics: `prometheus-client`. Labels are bounded outcomes (`success`, `error`, `no_stars`, `exception`), never user or chat identifiers.
- Probes: a small stdlib HTTP server on a daemon thread, bound to `127.0.0.1`, with `/health` (always 200 while the process runs), `/ready` (503 until the process says it is ready) and `/metrics`.
- Each process has its own probe port: API `PROBE_PORT_API` (9100), listener `PROBE_PORT_LISTENER` (9101).
- The public API keeps `/health` only, for the reverse proxy.
- Readiness does not call Telegram per request. The last successful Telegram call is a gauge instead.

## Consequences

- A host firewall or a reverse proxy must not forward ports 9100 and 9101.
- Metrics are per process; a dashboard reads both ports.
- No OpenTelemetry tracing (not in the workspace policy).

Related: [0001-database-portability.md](0001-database-portability.md), [../runbooks/operations.md](../runbooks/operations.md).
