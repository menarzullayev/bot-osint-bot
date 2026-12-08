"""Logs, errors, metrics and probes (0007.15, 0008.22).

- structlog JSON on stdout; never tokens, passwords, session strings or message texts in logs.
- Sentry only when SENTRY_DSN is set; user information is not collected.
- Prometheus metrics with no user_id / chat_id labels.
- /health, /ready and /metrics are served by a loopback-only server (127.0.0.1), never on the
  public API port. Each long-running process uses its own probe port.
"""

import logging
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import sentry_sdk
import structlog
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, generate_latest

PROBE_HOST = "127.0.0.1"

SEARCH_REQUESTS = Counter("osint_search_requests_total", "Search requests by outcome", ["outcome"])
STORY_SYNC_RUNS = Counter("osint_story_sync_runs_total", "Story sync runs by result", ["result"])
STORIES_SENT = Counter("osint_stories_sent_total", "Stories sent to forum topics")
LAST_TELEGRAM_SUCCESS = Gauge(
    "osint_last_telegram_success_timestamp_seconds",
    "Unix time of the last successful Telegram call",
)


def configure_logging(level: str = "INFO") -> None:
    """Route stdlib and structlog records through one JSON renderer."""
    shared: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
    ]
    structlog.configure(
        processors=[*shared, structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            processor=structlog.processors.JSONRenderer(),
            foreign_pre_chain=shared,
        )
    )
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())
    # Pyrogram logs every update at INFO; warnings and errors are what the journal needs.
    logging.getLogger("pyrogram").setLevel(logging.WARNING)


def init_sentry(dsn: str, environment: str) -> None:
    if not dsn:
        return
    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        # sentry-sdk 3: user information is not collected (replaces send_default_pii).
        data_collection={"user_info": False},
        traces_sample_rate=0.0,
    )


class ProbeServer:
    """Loopback HTTP server with /health, /ready and /metrics, run on a daemon thread."""

    def __init__(self, port: int) -> None:
        self._ready = False
        handler = type("ProbeHandler", (_ProbeHandler,), {"probe": self})
        self._httpd = ThreadingHTTPServer((PROBE_HOST, port), handler)
        self._thread = threading.Thread(
            target=self._httpd.serve_forever, name="probes", daemon=True
        )

    @property
    def ready(self) -> bool:
        return self._ready

    @property
    def address(self) -> tuple[str, int]:
        host, port = self._httpd.server_address[:2]
        return str(host), int(port)

    def set_ready(self, value: bool) -> None:
        self._ready = value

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
