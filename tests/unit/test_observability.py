"""Probes bind to loopback only and answer /health, /ready and /metrics (0008.22)."""

import http.client

import pytest

from osint_bot.infrastructure.observability import ProbeServer


def _get(probe: ProbeServer, path: str) -> tuple[int, bytes]:
    host, port = probe.address
    conn = http.client.HTTPConnection(host, port, timeout=5)
    try:
        conn.request("GET", path)
        response = conn.getresponse()
        return response.status, response.read()
    finally:
        conn.close()


READY = {"value": False}


@pytest.fixture
def probe() -> ProbeServer:
    READY["value"] = False
    server = ProbeServer(0, ready_check=lambda: READY["value"])  # port 0: the OS picks a free port
    server.start()
    yield server
    server.stop()


def test_binds_to_loopback_only(probe: ProbeServer) -> None:
    assert probe.address[0] == "127.0.0.1"


def test_health_is_always_ok(probe: ProbeServer) -> None:
    status, body = _get(probe, "/health")
    assert status == 200
    assert b'"ok"' in body


def test_ready_is_503_until_the_process_says_ready(probe: ProbeServer) -> None:
    assert _get(probe, "/ready")[0] == 503
    READY["value"] = True
    assert _get(probe, "/ready")[0] == 200
    READY["value"] = False
    assert _get(probe, "/ready")[0] == 503


def test_metrics_exposes_prometheus_text_without_user_labels(probe: ProbeServer) -> None:
    status, body = _get(probe, "/metrics")
    assert status == 200
    text = body.decode()
    assert "osint_search_requests_total" in text
    assert "user_id" not in text
    assert "chat_id" not in text


def test_unknown_path_is_404(probe: ProbeServer) -> None:
    assert _get(probe, "/admin")[0] == 404
