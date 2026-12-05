import os
import importlib
import selectors
import signal
import subprocess
import sys
import time
from pathlib import Path
from threading import Event
from unittest.mock import Mock

import pytest

@pytest.fixture
def poller():
    # Import after support_settings has supplied isolated provider configuration.
    return importlib.import_module("app.poller")


@pytest.mark.skipif(sys.platform == "win32", reason="Worker signal contract targets Linux/macOS")
@pytest.mark.parametrize("sig", [signal.SIGTERM, signal.SIGINT])
def test_signal_finishes_current_item_and_starts_no_next_item(sig):
    root = Path(__file__).resolve().parents[1]
    env = {**os.environ, "DATABASE_URL": "postgresql://localhost/pingo_test",
           "DASHBOARD_PASSWORD": "test", "PYTHONUNBUFFERED": "1",
           "PYTHONPATH": str(root) + os.pathsep + os.environ.get("PYTHONPATH", "")}
    process = subprocess.Popen(
        [sys.executable, "-B", str(Path(__file__).parent / "fixtures/poller_signal_worker.py")],
        env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            assert selector.select(timeout=10), "Worker did not start"
        first = process.stdout.readline()
        assert first.strip() == "item-started:first"
        process.send_signal(sig)
        output, errors = process.communicate(timeout=5)
        assert process.returncode == 0, errors
        assert "item-finished:first" in output
        assert "client-closed" in output
        assert "item-started:second" not in output
        assert '"event":"poller_stopped"' in errors
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate()


def test_stop_before_poll_does_not_open_client(monkeypatch, poller):
    stop = Event()
    stop.set()
    client = Mock()
    monkeypatch.setattr(poller, "Gmail", client)
    assert poller.poll_once(stop_event=stop) == {"found": 0, "failed": 0}
    client.assert_not_called()


@pytest.mark.skipif(sys.platform == "win32", reason="Worker deadline uses POSIX timers")
def test_worker_deadline_interrupts_blocked_work(poller):
    started = time.monotonic()
    with pytest.raises(poller.WorkItemTimeout), poller.item_deadline(0.05):
        time.sleep(2)
    assert time.monotonic() - started < 1
    assert signal.getitimer(signal.ITIMER_REAL)[0] == 0
