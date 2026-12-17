"""One serial pilot, shared by every synchronous HTTP client. No network on import."""

import re
from collections import Counter
from contextlib import contextmanager
from threading import Lock
from unittest.mock import patch

import httpx

from buscai.pricing.currency import BCB_PTAX_OLINDA_URL
from buscai.search.ebay_auth import EBAY_TOKEN_URL
from buscai.search.ebay_backend import EBAY_BROWSE_SEARCH_URL

_LIMITS = {"gemini": 8, "search": 3, "getItem": 10, "oauth": 2, "ptax": 1}
_ROUTES = {
    ("POST", EBAY_TOKEN_URL): "oauth",
    ("GET", EBAY_BROWSE_SEARCH_URL): "search",
    ("GET", BCB_PTAX_OLINDA_URL): "ptax",
}


class PilotStopped(RuntimeError):
    """No further requests are allowed in this run."""


def _operation(request: httpx.Request) -> str | None:
    url = request.url
    if url.scheme != "https" or url.port is not None or url.userinfo:
        return None
    if request.method == "POST" and url.host == "generativelanguage.googleapis.com":
        if re.fullmatch(r"/v1(?:beta)?/models/[\w.-]+:generateContent", url.path):
            return "gemini"
    if request.method == "GET" and url.host == "api.ebay.com":
        if re.fullmatch(r"/buy/browse/v1/item/[\w|-]+", url.path):
            return "getItem"
    return _ROUTES.get((request.method, f"https://{url.host}{url.path}"))


class PilotBudget:
    """Serialize dispatch as well as accounting so a 429 halts queued senders."""

    def __init__(self, *, total: int = 24):
        if type(total) is not int or not 0 <= total <= 24:
            raise ValueError("Invalid pilot limit")
        self._remaining = total
        self._reason: str | None = None
        self._counts: Counter[str] = Counter()
        self._lock = Lock()

    def counts(self) -> dict[str, int]:
        with self._lock:
            return dict(self._counts)

    @property
    def reason(self) -> str | None:
        with self._lock:
            return self._reason

    @property
    def stopped(self) -> bool:
        return self.reason is not None

    def check(self) -> None:
        """Check after every turn, even when a provider returned a fallback."""
        if reason := self.reason:
            raise PilotStopped(reason)

    @contextmanager
    def guarded_turn(self):
        """Dedicated serial test process only. Check every HTTPX dispatch, including redirects."""
        self.check()
        dispatch = httpx.Client._send_single_request

        def reject():
            with self._lock:
                self._reason = self._reason or "Unmanaged HTTP client"
                raise PilotStopped(self._reason)

        def checked(client, request):
            transport = client._transport_for_url(request.url)
            if not isinstance(transport, PilotTransport) or transport._budget is not self:
                reject()
            return dispatch(client, request)

        async def reject_async(client, request):
            reject()

        with patch.object(httpx.Client, "_send_single_request", checked), patch.object(
            httpx.AsyncClient, "_send_single_request", reject_async
        ):
            yield
        self.check()

    def send(self, request: httpx.Request, transport: httpx.BaseTransport) -> httpx.Response:
        with self._lock:
            op = _operation(request)
            if not op or not self._remaining or self._counts[op] >= _LIMITS[op]:
                self._reason = self._reason or ("Unknown route" if not op else "Attempt limit reached")
            if self._reason:
                raise PilotStopped(self._reason)
            self._remaining -= 1
            self._counts[op] += 1
            response = transport.handle_request(request)
            if response.status_code == 429:
                self._reason = "HTTP 429"
                response.close()
                raise PilotStopped(self._reason)
            return response


class PilotTransport(httpx.BaseTransport):
    """Wrap a single-attempt transport below SDK retries and redirects."""

    def __init__(self, budget: PilotBudget, *, mock: httpx.MockTransport | None = None):
        self._budget = budget
        self._inner = mock if mock is not None else httpx.HTTPTransport(retries=0, trust_env=False)

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        return self._budget.send(request, self._inner)

    def close(self) -> None:
        self._inner.close()
