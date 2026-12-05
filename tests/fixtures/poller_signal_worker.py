"""Subprocess workload for testing actual worker signals without external APIs."""
import time

from app import poller


class FakeGmail:
    def list_new_message_ids(self, max_results=1):
        return ["first", "second"]

    def close(self):
        print("client-closed", flush=True)


def handle(_gmail, message_id):
    print("item-started:" + message_id, flush=True)
    time.sleep(0.3)
    print("item-finished:" + message_id, flush=True)


poller.Gmail = FakeGmail
poller.handle_message = handle
poller.main()
