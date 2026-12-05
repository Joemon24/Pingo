"""Google discovery-client adapter with explicit timeouts and no request replay."""
import httplib2
import requests
from google.auth.transport.requests import Request
from requests.adapters import HTTPAdapter

GMAIL_TIMEOUT_SECONDS = 15


class GmailTransport:
    def __init__(self, credentials, timeout: float = GMAIL_TIMEOUT_SECONDS):
        self.credentials = credentials
        self.timeout = timeout
        self.session = requests.Session()
        # In particular, an ambiguous POST send must never be retried here.
        self.session.mount("https://", HTTPAdapter(max_retries=0))
        self.session.mount("http://", HTTPAdapter(max_retries=0))
        self.auth_request = Request(self.session)

    def _refresh_request(self, url, method="GET", body=None, headers=None, **_kwargs):
        return self.auth_request(url, method=method, body=body, headers=headers, timeout=self.timeout)

    def request(self, uri, method="GET", body=None, headers=None, **_kwargs):
        headers = dict(headers or {})
        # Refresh expired credentials before the request, not by replaying a 401.
        self.credentials.before_request(self._refresh_request, method, uri, headers)
        response = self.session.request(
            method, uri, data=body, headers=headers, timeout=self.timeout,
            allow_redirects=False,
        )
        return httplib2.Response({**response.headers, "status": str(response.status_code)}), response.content

    def close(self):
        self.session.close()
