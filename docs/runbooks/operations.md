# Operations runbook

Owner: repository owner. Deploys happen only with the owner's approval.

## Start

```bash
uv sync --frozen --no-dev
./start.sh                      # runs src/osint_bot/runtime/run_all.py
```

`run_all` migrates the database, starts the userbot listener, then the API on port 8000.

## Database

### Existing SQLite database (created before migrations)

The baseline revision adopts the existing tables unchanged and keeps their rows, so no stamp step is needed. Back up the file first (`database/osint.db`, with `-wal` and `-shm` if present), then:

```bash
DATABASE_URL=sqlite+aiosqlite:///database/osint.db uv run alembic upgrade head
```

Check that the rows are still there (for example the `users` and `story_targets` counts) before you start the service.

### New database

`run_all` creates the schema on first start. Or run `uv run alembic upgrade head` manually.

### Check the schema

```bash
uv run alembic current
uv run alembic history
```

### Rollback

`uv run alembic downgrade -1` reverts the last revision. The baseline downgrade drops every bot table: never run it on a database with data unless you have a verified backup.

## Secrets

- Production values are in sops + age files named `*.enc.env` (rules in `.sops.yaml`).
- Decrypt only on the host that runs the bot, with the age key stored outside the repository: `sops -d <file>.enc.env`. Never print the output into a log or a chat.
- The userbot session file (`USERBOT_SESSION_PATH`) is a secret: keep its permissions at `600` and outside git.

## Probes

```bash
curl -s http://127.0.0.1:9100/health    # API process
curl -s http://127.0.0.1:9101/ready     # listener process; 503 until the Telegram session is up
curl -s http://127.0.0.1:9101/metrics
```

Do not expose 9100 or 9101 through a reverse proxy or a firewall rule.

## Logs and errors

- Logs are JSON lines on stdout (journald under systemd): `journalctl -u osint-story-monitor -f`.
- Errors go to Sentry when `SENTRY_DSN` is set.

## Rollback of the code

1. Stop the service.
2. Check out the previous tag.
3. Start the service; `run_all` checks the migration state first.
4. If a migration changed data, restore the backup taken before it; do not downgrade a live database blindly.
