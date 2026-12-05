"""Per-execution evidence, without raw customer or model messages."""
from contextvars import ContextVar
from time import perf_counter, time
from typing import Any
from uuid import uuid4
import json
import logging
import math
import re
from datetime import datetime, timezone

from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram, start_http_server
from prometheus_client.core import GaugeMetricFamily

correlation: ContextVar[str | None] = ContextVar("correlation", default=None)
EVENTS = {"http_request", "database_unavailable", "poll_complete", "poll_failed",
          "poller_started", "poller_stopped", "item_failed", "processing_failed",
          "processing_complete", "lease_superseded", "attempts_exhausted",
          "citation_failed", "invalid_model_output", "provider_failed", "knowledge_failed",
          "delivery_failed", "startup_config_invalid", "stage_complete", "external_log"}
STAGES = {"http", "poll", "processing", "generation", "classification", "retrieval", "citation_check", "database", "delivery", "runtime"}
OUTCOMES = {"success", "failure", "started", "stopped", "skipped", "unknown"}


class SafeJSONFormatter(logging.Formatter):
    """Allowlist fields; never format arbitrary messages, arguments or traceback text."""
    def format(self, record):
        event = getattr(record, "event", "external_log")
        stage = getattr(record, "stage", "runtime")
        outcome = getattr(record, "outcome", "unknown")
        duration = getattr(record, "duration", 0.0)
        if not isinstance(duration, (int, float)) or not math.isfinite(duration):
            duration = 0.0
        return json.dumps({
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": record.levelname if record.levelname in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"} else "INFO",
            "event": event if isinstance(event, str) and event in EVENTS else "external_log",
            "stage": stage if isinstance(stage, str) and stage in STAGES else "runtime",
            "duration": round(max(0.0, duration), 6),
            "outcome": outcome if isinstance(outcome, str) and outcome in OUTCOMES else "unknown",
            # Never trust caller-supplied headers, provider IDs or LogRecord extras.
            "correlation_id": correlation.get() if isinstance(correlation.get(), str) and re.fullmatch(r"[0-9a-f]{32}", correlation.get()) else new_trace(),
        }, separators=(",", ":"))


def configure_logging():
    handler = logging.StreamHandler()
    handler.setFormatter(SafeJSONFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.INFO)
    # A logging-internal error must never dump the original record to stderr.
    logging.raiseExceptions = False
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logger = logging.getLogger(name)
        logger.handlers = []
        logger.propagate = True
    logging.getLogger("uvicorn.access").disabled = True


def log_event(event, stage="runtime", outcome="unknown", duration=0.0, level=logging.INFO):
    logging.getLogger("pingo").log(level, "", extra={
        "event": event, "stage": stage, "outcome": outcome, "duration": duration,
    })


registry = CollectorRegistry()
process_started = Gauge("pingo_process_started_timestamp_seconds", "Exporter process start time", registry=registry)
process_started.set(time())
http_requests = Counter("pingo_http_requests_total", "HTTP responses", ["route", "method", "status"], registry=registry)
http_latency = Histogram("pingo_http_request_duration_seconds", "HTTP duration", ["route", "method"], registry=registry)
poll_outcomes = Counter("pingo_poll_outcomes_total", "Completed poll attempts", ["outcome"], registry=registry)
for outcome in ("success", "failure"):
    poll_outcomes.labels(outcome)


class DatabaseCollector:
    def collect(self):
        from app import db
        ready, last, counts = db.observation_snapshot()
        readiness = GaugeMetricFamily("pingo_database_ready", "Config, database, schema and seed readiness")
        readiness.add_metric([], ready)
        yield readiness
        heartbeat = GaugeMetricFamily("pingo_poller_last_success_timestamp_seconds", "Persisted last fully successful poll; zero before first success")
        heartbeat.add_metric([], last)
        yield heartbeat
        events = GaugeMetricFamily("pingo_events", "Stored events by bounded status", labels=["status"])
        for status in ("processing", "processed", "skipped", "failed"):
            events.add_metric([status], counts.get(status, 0))
        yield events


registry.register(DatabaseCollector())


def start_metrics():
    from app.config import settings
    return start_http_server(settings.metrics_port, addr=settings.metrics_host, registry=registry)


def poll_completed(result, started):
    from app import db
    outcome = "failure" if result["failed"] else "success"
    if outcome == "success":
        db.record_poll_success()
    poll_outcomes.labels(outcome).inc()
    log_event("poll_complete", "poll", outcome, perf_counter() - started)

evaluation_capture: ContextVar[dict | None] = ContextVar("evaluation_capture", default=None)

execution: ContextVar[list[dict[str, Any]] | None] = ContextVar("execution", default=None)


def record(stage: str, started: float, **details: Any) -> None:
    log_event("stage_complete", stage, "success" if details.get("status") == "ok" else "failure", perf_counter() - started)
    entries = execution.get()
    if entries is not None:
        entries.append({"stage": stage, "latency_ms": round((perf_counter() - started) * 1000, 2), **details})


def model_run(agent: Any, prompt: str, stage: str) -> Any:
    started = perf_counter()
    try:
        result = agent.run_sync(prompt)
        capture = evaluation_capture.get()
        if capture is not None and stage == "generation":
            capture["generated_draft"] = result.output.model_dump()
        usage = result.usage
        record(stage, started, status="ok", input_tokens=usage.input_tokens, output_tokens=usage.output_tokens)
        return result.output
    except Exception as exc:
        record(stage, started, status="failed", error_type=type(exc).__name__)
        raise


def new_trace() -> str:
    return uuid4().hex
