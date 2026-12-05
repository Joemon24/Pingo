import importlib
import os
from pathlib import Path
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings


def configured(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test")
    return Settings(database_url="postgresql://localhost/pingo_test", dashboard_password="test")


@pytest.mark.parametrize("interval", [0, -1, 3601])
def test_poll_interval_bounds(interval):
    with pytest.raises(ValidationError):
        Settings(poll_interval_seconds=interval)


@pytest.mark.parametrize("interval", [1, 3600])
def test_supported_config(monkeypatch, interval):
    settings = configured(monkeypatch)
    settings.poll_interval_seconds = interval
    settings.validate_runtime()


@pytest.mark.parametrize("change", [
    {"dry_run": False}, {"delivery_enabled": True}, {"dashboard_password": ""},
    {"google_refresh_token": " "}, {"database_url": "not-a-postgres-url"},
    {"poll_interval_seconds": 0},
])
def test_startup_and_readiness_reject_same_invalid_config(monkeypatch, change):
    main = importlib.import_module("app.main")
    settings = configured(monkeypatch)
    for key, value in change.items():
        setattr(settings, key, value)
    monkeypatch.setattr(main, "settings", settings)
    with pytest.raises(ValueError), TestClient(main.app):
        pass
    assert TestClient(main.app).get("/ready").status_code == 503


def test_startup_accepts_valid_draft_only_config(monkeypatch):
    main = importlib.import_module("app.main")
    monkeypatch.setattr(main, "settings", configured(monkeypatch))
    with TestClient(main.app) as client:
        assert client.get("/live").status_code == 200


def test_missing_provider_config_is_redacted(monkeypatch):
    settings = configured(monkeypatch)
    monkeypatch.delenv("GROQ_API_KEY")
    with pytest.raises(ValueError, match="Required service configuration is missing"):
        settings.validate_runtime()


@pytest.mark.parametrize("entrypoint", ["worker", "web"])
def test_real_process_fails_startup_before_provider_initialization(entrypoint):
    command = ([sys.executable, "-B", "-m", "app.poller"] if entrypoint == "worker" else
               [sys.executable, "-B", "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "0"])
    env = {**os.environ, "GROQ_API_KEY": "", "DASHBOARD_PASSWORD": "test"}
    result = subprocess.run(command, env=env, cwd=Path(__file__).resolve().parents[1],
                            capture_output=True, text=True, timeout=15)
    assert result.returncode != 0
    assert "Required service configuration is missing" in result.stderr
    assert "GroqProvider" not in result.stderr
