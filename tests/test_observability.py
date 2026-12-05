import io
import json
import logging
import re
import time
import os
import subprocess
from urllib.error import HTTPError
from unittest.mock import Mock
from urllib.request import urlopen

from fastapi.testclient import TestClient
from prometheus_client import generate_latest
import pytest

from app import db, telemetry


def test_json_logs_drop_sensitive_messages_exceptions_and_extras():
    output = io.StringIO()
    handler = logging.StreamHandler(output)
    handler.setFormatter(telemetry.SafeJSONFormatter())
    logger = logging.getLogger("redaction-test")
    logger.handlers = [handler]
    logger.propagate = False
    logger.setLevel(logging.INFO)
    secret = "fake-secret-observation-98765"
    address = "customer@example.invalid"
    token = telemetry.correlation.set(telemetry.new_trace())
    try:
        try:
            raise ValueError(f"{secret} {address} provider-message-123 https://accounts.google.com/?code={secret}")
        except ValueError:
            logger.exception("%s %s", secret, address, extra={
                "event": secret, "stage": address, "outcome": secret,
                "correlation_id": address, "body": secret, "duration": float("nan"),
            })
        row = json.loads(output.getvalue())
        assert secret not in output.getvalue()
        assert address not in output.getvalue()
        assert "provider-message-123" not in output.getvalue()
        assert "accounts.google.com" not in output.getvalue()
        assert set(row) == {"timestamp", "level", "event", "stage", "duration", "outcome", "correlation_id"}
        assert row["correlation_id"] == telemetry.correlation.get()
        assert re.fullmatch("[0-9a-f]{32}", row["correlation_id"])
        assert row["duration"] == 0
    finally:
        telemetry.correlation.reset(token)
        logger.handlers = []


def test_http_metrics_use_templates_and_do_not_expose_public_metrics(monkeypatch):
    from app import main
    monkeypatch.setattr(db, "observation_snapshot", lambda: (1, 123.0, {"processed": 2}))
    client = TestClient(main.app)
    for path in ("/api/queue/912345", "/api/queue/987654", "/customer@example.invalid?token=fake-secret-path", "/metrics"):
        response = client.get(path)
        assert response.status_code in (401, 404, 429)
    text = generate_latest(telemetry.registry).decode()
    assert 'route="/api/queue/{event_id}"' in text
    assert 'route="unmatched"' in text
    assert "pingo_http_request_duration_seconds_bucket" in text
    assert "pingo_database_ready 1.0" in text
    assert 'pingo_events{status="processed"} 2.0' in text
    for value in ("912345", "987654", "customer@", "fake-secret-path"):
        assert value not in text


def test_http_5xx_and_latency_are_recorded(monkeypatch):
    from app import main
    import psycopg
    monkeypatch.setattr(type(main.settings), "validate_runtime", lambda self: None)
    monkeypatch.setattr(db, "connect", Mock(side_effect=psycopg.OperationalError("fake-secret-db")))
    client = TestClient(main.app)
    assert client.get("/ready").status_code == 503
    monkeypatch.setattr(db, "observation_snapshot", lambda: (0, 0, {}))
    text = generate_latest(telemetry.registry).decode()
    assert 'pingo_http_requests_total{method="GET",route="/ready",status="503"}' in text
    assert "fake-secret-db" not in text


def test_separate_exporter_is_loopback_by_default_and_serves_metrics(monkeypatch):
    from app.config import Settings, settings
    assert Settings().metrics_host == "127.0.0.1"
    monkeypatch.setattr(settings, "metrics_host", "127.0.0.1")
    monkeypatch.setattr(settings, "metrics_port", 0)
    monkeypatch.setattr(db, "observation_snapshot", lambda: (1, 42, {}))
    server, thread = telemetry.start_metrics()
    try:
        assert server.server_address[0] == "127.0.0.1"
        with urlopen(f"http://127.0.0.1:{server.server_port}/metrics", timeout=3) as response:
            assert response.status == 200
            assert b"pingo_poller_last_success_timestamp_seconds 42.0" in response.read()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_failed_poll_does_not_update_heartbeat(monkeypatch):
    heartbeat = Mock()
    monkeypatch.setattr(db, "record_poll_success", heartbeat)
    before = telemetry.poll_outcomes.labels("failure")._value.get()
    telemetry.poll_completed({"found": 1, "failed": 1}, time.perf_counter())
    heartbeat.assert_not_called()
    assert telemetry.poll_outcomes.labels("failure")._value.get() == before + 1


def test_snapshot_failure_is_zero_and_private(monkeypatch):
    import psycopg
    monkeypatch.setattr(type(db.settings), "validate_runtime", lambda self: None)
    monkeypatch.setattr(db, "connect", Mock(side_effect=psycopg.OperationalError("fake-secret-db")))
    assert db.observation_snapshot() == (0, 0.0, {})


@pytest.mark.skipif(os.getenv("PINGO_ALERT_DRILL") != "1", reason="Explicit isolated Compose alert drill only")
def test_alerts_fire_and_clear_against_disposable_compose():
    """Never mutate a server unless its dedicated disposable-drill label is present."""
    def docker(*args):
        result = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=30)
        assert result.returncode == 0, "Disposable drill Docker command failed; output withheld"
        return result.stdout

    container = "pingo-phase4-postgres-1"
    assert docker("inspect", "--format", '{{index .Config.Labels "pingo.test"}}', container).strip() == "observability"
    assert docker("inspect", "--format", '{{index .Config.Labels "com.docker.compose.project"}}', container).strip() == "pingo-phase4"

    def sql(command):
        docker("exec", container, "psql", "-U", "pingo", "-d", "pingo", "-v", "ON_ERROR_STOP=1", "-c", command)

    def api(path):
        return json.loads(docker("exec", "pingo-phase4-prometheus-1", "wget", "-qO-",
                                 "http://127.0.0.1:9090/api/v1/" + path))["data"]

    def alerts():
        return {row["labels"]["alertname"] for row in api("alerts")["alerts"] if row["state"] == "firing"}

    def wait_for(predicate, timeout=110):
        started = time.monotonic()
        while time.monotonic() - started < timeout:
            if predicate():
                return round(time.monotonic() - started, 1)
            time.sleep(5)
        pytest.fail("Expected live Prometheus alert transition did not occur")

    sql("INSERT INTO poller_state(id,last_success) VALUES(1,clock_timestamp()-interval '11 minutes') "
        "ON CONFLICT(id) DO UPDATE SET last_success=excluded.last_success")
    try:
        elapsed = wait_for(lambda: "PingoPollerStalled" in alerts())
        print(f"poller_stalled=firing after {elapsed}s (real DB heartbeat aged 11 minutes)", flush=True)
    finally:
        sql("UPDATE poller_state SET last_success=clock_timestamp() WHERE id=1")
    elapsed = wait_for(lambda: "PingoPollerStalled" not in alerts())
    print(f"poller_stalled=cleared after {elapsed}s", flush=True)

    sql("ALTER TABLE knowledge_base RENAME TO knowledge_base_drill")
    try:
        # Cause real 503s for longer than the alert hold; not synthetic metric injection.
        started = time.monotonic()
        count = 0
        while time.monotonic() - started < 80:
            with pytest.raises(HTTPError) as error:
                urlopen("http://127.0.0.1:18040/ready", timeout=5)
            assert error.value.code == 503
            count += 1
            time.sleep(0.5)
        # Scrape phase + evaluation phase + the 60s hold can exceed 80s.
        wait_for(lambda: "PingoServiceUnhealthy" in alerts())
        print(f"service_unhealthy=firing; {count} actual readiness HTTP 503 responses over 80s", flush=True)
    finally:
        sql("ALTER TABLE knowledge_base_drill RENAME TO knowledge_base")
        sql("UPDATE poller_state SET last_success=clock_timestamp() WHERE id=1")
    def ready_again():
        rows = api("query?query=pingo_database_ready")["result"]
        return len(rows) == 2 and all(row["value"][1] == "1" for row in rows)
    wait_for(ready_again)
    # The aggregated rate branch has no job/instance labels; distinguish it from
    # a stale readiness alert awaiting its next rule evaluation.
    wait_for(lambda: any(row["labels"]["alertname"] == "PingoServiceUnhealthy"
                         and "job" not in row["labels"] and row["state"] == "firing"
                         for row in api("alerts")["alerts"]))
    print("database_ready=1; service alert still firing from sustained HTTP 5xx rate", flush=True)
    elapsed = wait_for(lambda: "PingoServiceUnhealthy" not in alerts(), timeout=180)
    print(f"service_unhealthy=cleared after {elapsed}s as the 2-minute error-rate window drained", flush=True)
