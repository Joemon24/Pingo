from unittest.mock import Mock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
import time

import pytest
import requests
from googleapiclient.errors import HttpError
from googleapiclient.http import HttpRequest

from app import db
from app.gmail_transport import GmailTransport


def test_database_connect_sets_session_timeouts(monkeypatch):
    monkeypatch.setattr(db.settings, "database_url", "postgresql://localhost/pingo_test")
    connect = Mock()
    monkeypatch.setattr(db.psycopg, "connect", connect)
    db.connect()
    assert connect.call_args.kwargs["connect_timeout"] == 5
    assert connect.call_args.kwargs["options"] == "-c statement_timeout=10000 -c lock_timeout=2000"


@pytest.mark.parametrize("outcome", ["timeout", "unauthorized", "redirect"])
def test_gmail_post_is_bounded_and_never_replayed(outcome):
    creds = Mock()
    transport = GmailTransport(creds)
    try:
        request = Mock(return_value=Mock(
            status_code=401 if outcome == "unauthorized" else 307,
            headers={"content-type": "application/json"}, content=b"{}",
        ))
        transport.session.request = request
        if outcome == "timeout":
            request.side_effect = requests.Timeout
            with pytest.raises(requests.Timeout):
                transport.request("https://gmail.googleapis.com/test", method="POST", body=b"test")
        else:
            response, _ = transport.request("https://gmail.googleapis.com/test", method="POST", body=b"test")
            assert response.status == (401 if outcome == "unauthorized" else 307)
        request.assert_called_once()
        assert request.call_args.kwargs["timeout"] == 15
        assert request.call_args.kwargs["allow_redirects"] is False
        assert transport.session.get_adapter("https://").max_retries.total == 0
        creds.before_request.assert_called_once()
    finally:
        transport.close()


def test_token_refresh_uses_same_timeout():
    transport = GmailTransport(Mock())
    try:
        request = Mock()
        transport.auth_request = request
        transport._refresh_request("https://oauth2.googleapis.com/token", timeout=120)
        assert request.call_args.kwargs["timeout"] == 15
    finally:
        transport.close()


@pytest.mark.parametrize("behavior", ["unauthorized", "timeout"])
def test_real_discovery_client_does_not_replay_post(behavior):
    calls = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            calls.append(self.command)
            self.rfile.read(int(self.headers.get("Content-Length", "0")))
            if behavior == "timeout":
                time.sleep(0.2)
            self.send_response(401)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            try:
                self.wfile.write(b'{"error":{"message":"test rejection"}}')
            except BrokenPipeError:
                pass

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
    thread.start()
    transport = GmailTransport(Mock(), timeout=0.05)
    try:
        request = HttpRequest(
            transport, lambda response, content: content,
            f"http://127.0.0.1:{server.server_port}/send", method="POST", body=b"test",
        )
        expected = requests.Timeout if behavior == "timeout" else HttpError
        with pytest.raises(expected):
            request.execute(num_retries=0)
        assert calls == ["POST"]
    finally:
        transport.close()
        server.shutdown()
        thread.join(timeout=2)
        server.server_close()
