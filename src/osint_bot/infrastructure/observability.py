"""Logs, errors, metrics and probes (0007.15, 0008.22).

- structlog JSON on stdout; never tokens, passwords, session strings or message texts in logs.
- Sentry only when SENTRY_DSN is set; user information is not collected.
- Prometheus metrics with no user_id / chat_id labels.
- /health, /ready and /metrics are served by a loopback-only server (127.0.0.1), never on the
  public API port. Each long-running process uses its own probe port.
"""

import logging
import re
import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import sentry_sdk
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, generate_latest
from sentry_sdk import Transport
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.types import Event, Hint

from osint_bot.infrastructure.logging_setup import configure_logging as configure_logging

# Kurigram logs every update at INFO; warnings and errors are what the journal needs.
logging.getLogger("pyrogram").setLevel(logging.WARNING)

PROBE_HOST = "127.0.0.1"

SEARCH_REQUESTS = Counter("osint_search_requests_total", "Search requests by outcome", ["outcome"])
STORY_SYNC_RUNS = Counter("osint_story_sync_runs_total", "Story sync runs by result", ["result"])
STORIES_SENT = Counter("osint_stories_sent_total", "Stories sent to forum topics")
LAST_TELEGRAM_SUCCESS = Gauge(
    "osint_last_telegram_success_timestamp_seconds",
    "Unix time of the last successful Telegram call",
)


# Bot tokens appear in Bot API URLs, which network errors quote.
_TOKEN = re.compile(r"\d{6,}:[A-Za-z0-9_-]{30,}")


def _redact(value: Any) -> Any:
    if isinstance(value, str):
        return _TOKEN.sub("[token]", value)
    if isinstance(value, dict):
        return {key: _redact(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


def _scrub(event: Event, hint: Hint) -> Event:
    # Log arguments carry user and chat ids: keep only the message template.
    entry = event.get("logentry")
    if entry:
        record = hint.get("log_record")
        if record is not None and isinstance(record.msg, dict):
            message = str(record.msg.get("event", ""))
        else:
            message = str(entry.get("message", ""))
        event["logentry"] = {"message": message}
    event.pop("extra", None)
    cleaned: Event = _redact(event)
    return cleaned


def init_sentry(dsn: str, environment: str, *, transport: Transport | None = None) -> None:
    """Sentry without local variables, user data, breadcrumbs or request data (template guard)."""
    if not dsn:
        return
    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        transport=transport,
        before_send=_scrub,
        data_collection={
            "user_info": False,
            "stack_frame_variables": False,
            "http_bodies": [],
            "cookies": {"mode": "off"},
            "url_query_params": {"mode": "off"},
            "database_query_data": False,
            "queues": False,
        },
        max_breadcrumbs=0,
        auto_enabling_integrations=False,
        # Handlers catch and log their errors: this is what sends them (level=None: no breadcrumbs).
        integrations=[LoggingIntegration(level=None, event_level=logging.ERROR)],
        traces_sample_rate=0.0,
    )


class ProbeServer:
    """Loopback HTTP server with /health, /ready and /metrics, run on a daemon thread."""

    def __init__(self, port: int, ready_check: Callable[[], bool] | None = None) -> None:
        # /ready answers the process's live readiness (the heartbeat's state), never a manual flag.
        self._ready_check = ready_check
        handler = type("ProbeHandler", (_ProbeHandler,), {"probe": self})
        self._httpd = ThreadingHTTPServer((PROBE_HOST, port), handler)
        self._thread = threading.Thread(
            target=self._httpd.serve_forever, name="probes", daemon=True
        )

    @property
    def ready(self) -> bool:
        return self._ready_check is not None and self._ready_check()

    @property
    def address(self) -> tuple[str, int]:
        host, port = self._httpd.server_address[:2]
        return str(host), int(port)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()


class _ProbeHandler(BaseHTTPRequestHandler):
    probe: ProbeServer

    def do_GET(self) -> None:
        if self.path == "/health":
            self._send(200, b'{"status":"ok"}', "application/json")
        elif self.path == "/ready":
            if self.probe.ready:
                self._send(200, b'{"status":"ready"}', "application/json")
            else:
                self._send(503, b'{"status":"not_ready"}', "application/json")
        elif self.path == "/metrics":
            self._send(200, generate_latest(), CONTENT_TYPE_LATEST)
        else:
            self._send(404, b'{"status":"not_found"}', "application/json")

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        # Probes are polled every few seconds; their access lines would only flood the journal.
        return
