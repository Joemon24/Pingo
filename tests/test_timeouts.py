from unittest.mock import Mock

import pytest
import requests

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
