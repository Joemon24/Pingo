import logging
import signal
from contextlib import contextmanager
from threading import Event

from google.auth.exceptions import RefreshError

from app.config import settings
from app.gmail import Gmail
from app.pipeline import handle_message, require_dry_run

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("poller")
WORK_ITEM_TIMEOUT_SECONDS = 180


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
                logger.error("Message handling failed (%s)", type(exc).__name__)
        return {"found": len(message_ids), "failed": failed}
    finally:
        gmail.close()


def main() -> None:
    settings.validate_runtime()
    require_dry_run()
    stop = Event()

    def request_stop(_signum, _frame):
        stop.set()

    previous = {sig: signal.signal(sig, request_stop) for sig in (signal.SIGTERM, signal.SIGINT)}
    logger.info("Polling every %s seconds", settings.poll_interval_seconds)
    try:
        while not stop.is_set():
            try:
                with item_deadline():
                    result = poll_once(max_results=1, stop_event=stop)
                if result["found"]:
                    logger.info("Inbox check found %s messages with %s errors", result["found"], result["failed"])
            except Exception as exc:
                logger.error("Poll failed (%s)", type(exc).__name__)
            stop.wait(settings.poll_interval_seconds)
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)
        logger.info("Poller stopped")


if __name__ == "__main__":
    main()
