import logging
import signal
from contextlib import contextmanager
from threading import Event
from time import perf_counter

from google.auth.exceptions import RefreshError

from app.config import settings
from app.gmail import Gmail
from app.pipeline import handle_message, require_dry_run
from app import telemetry

telemetry.configure_logging()
logger = logging.getLogger("poller")
# Reserve five seconds of Compose's 180-second stop budget for exporter cleanup.
WORK_ITEM_TIMEOUT_SECONDS = 175


class WorkItemTimeout(TimeoutError):
    pass


@contextmanager
def item_deadline(seconds: float = WORK_ITEM_TIMEOUT_SECONDS):
    """Bound one worker tick on the main thread (Linux/macOS)."""
    def expired(_signum, _frame):
        raise WorkItemTimeout("Worker item deadline exceeded")

    previous = signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def poll_once(max_results: int = 10, *, stop_event: Event | None = None) -> dict[str, int]:
    require_dry_run()
    if stop_event is not None and stop_event.is_set():
        return {"found": 0, "failed": 0}
    gmail = Gmail()
    try:
        message_ids = gmail.list_new_message_ids(max_results=max_results)
        failed = 0
        for message_id in message_ids:
            if stop_event is not None and stop_event.is_set():
                break
            try:
                handle_message(gmail, message_id)
            except (RefreshError, WorkItemTimeout):
                raise
            except Exception as exc:
                failed += 1
                # One bad email must not stop the loop.
                telemetry.log_event("item_failed", "processing", "failure", level=logging.ERROR)
        return {"found": len(message_ids), "failed": failed}
    finally:
        gmail.close()


def main() -> None:
    try:
        settings.validate_runtime()
    except ValueError:
        telemetry.log_event("startup_config_invalid", outcome="failure", level=logging.ERROR)
        raise
    require_dry_run()
    stop = Event()

    def request_stop(_signum, _frame):
        stop.set()

    previous = {sig: signal.signal(sig, request_stop) for sig in (signal.SIGTERM, signal.SIGINT)}
    server, thread = telemetry.start_metrics()
    telemetry.log_event("poller_started", "poll", "started")
    try:
        while not stop.is_set():
            token = telemetry.correlation.set(telemetry.new_trace())
            started = perf_counter()
            try:
                with item_deadline():
                    result = poll_once(max_results=1, stop_event=stop)
                    if not stop.is_set():
                        telemetry.poll_completed(result, started)
            except Exception as exc:
                telemetry.poll_outcomes.labels("failure").inc()
                telemetry.log_event("poll_failed", "poll", "failure", perf_counter() - started, logging.ERROR)
            finally:
                telemetry.correlation.reset(token)
            stop.wait(settings.poll_interval_seconds)
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
        telemetry.log_event("poller_stopped", "poll", "stopped")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # No raw startup exception/traceback, which can carry configuration values.
        raise SystemExit(1) from None
