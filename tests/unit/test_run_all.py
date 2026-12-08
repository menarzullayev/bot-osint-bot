"""run_all: migrate once, then start the listener and the API processes, stop them on Ctrl+C."""

import sys
from types import ModuleType
from typing import Any, ClassVar

import pytest

from osint_bot.runtime import run_all


class FakeProcess:
    instances: ClassVar[list[FakeProcess]] = []

    def __init__(self, target: Any, name: str) -> None:
        self.target = target
        self.name = name
        self.events: list[str] = []
        FakeProcess.instances.append(self)

    def start(self) -> None:
        self.events.append("start")

    def join(self) -> None:
        self.events.append("join")

    def terminate(self) -> None:
        self.events.append("terminate")


@pytest.fixture(autouse=True)
def _reset_fake_processes() -> None:
    FakeProcess.instances.clear()


def test_main_migrates_then_starts_listener_before_api(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr(run_all, "upgrade_to_head", lambda: calls.append("migrate"))
    monkeypatch.setattr(run_all.multiprocessing, "Process", FakeProcess)
    monkeypatch.setattr(run_all.time, "sleep", lambda _s: None)
    run_all.main()
    assert calls == ["migrate"]
    assert [p.name for p in FakeProcess.instances] == ["userbot-listener", "api-server"]
    assert all(p.events == ["start", "join"] for p in FakeProcess.instances)


def test_ctrl_c_terminates_both_children(monkeypatch: pytest.MonkeyPatch) -> None:
    class InterruptedProcess(FakeProcess):
        def join(self) -> None:
            # Ctrl+C arrives while waiting on the API; the cleanup joins must then return.
            if self.name == "api-server" and "join" not in self.events:
                self.events.append("join")
                raise KeyboardInterrupt
            self.events.append("join")

    monkeypatch.setattr(run_all, "upgrade_to_head", lambda: None)
    monkeypatch.setattr(run_all.multiprocessing, "Process", InterruptedProcess)
    monkeypatch.setattr(run_all.time, "sleep", lambda _s: None)
    run_all.main()
    for proc in InterruptedProcess.instances:
        assert "terminate" in proc.events


def test_run_api_serves_on_all_interfaces_port_8000(monkeypatch: pytest.MonkeyPatch) -> None:
    import uvicorn

    seen: dict[str, object] = {}

    def fake_run(app: str, **kwargs: object) -> None:
        seen["app"] = app
        seen.update(kwargs)

    monkeypatch.setattr(uvicorn, "run", fake_run)
    run_all.run_api()
    assert seen["app"] == "osint_bot.presentation.api.server:app"
    assert seen["port"] == 8000
    assert seen["host"] == "0.0.0.0"  # noqa: S104 - the Web App is public; probes stay on loopback


def test_run_userbot_listener_delegates_to_the_listener(monkeypatch: pytest.MonkeyPatch) -> None:
    started: list[str] = []
    fake_module = ModuleType("osint_bot.runtime.userbot_listener")
    fake_module.start_listener = lambda: started.append("listener")  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "osint_bot.runtime.userbot_listener", fake_module)
    run_all.run_userbot_listener()
    assert started == ["listener"]


def test_missing_credentials_stop_before_migration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(run_all, "require_telegram_credentials", _raise)
    monkeypatch.setattr(run_all, "upgrade_to_head", lambda: pytest.fail("must not migrate"))
    with pytest.raises(ValueError, match="missing"):
        run_all.main()


def _raise() -> None:
    raise ValueError("missing")
