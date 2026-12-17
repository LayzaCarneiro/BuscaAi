"""Offline verification of the pilot guard, with synthetic HTTP responses only."""

from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from _pilot_budget import PilotBudget, PilotStopped, PilotTransport
from google import genai
from google.genai import types

from buscai.pricing.currency import BCB_PTAX_OLINDA_URL
from buscai.search import EbayLiveBackend, EbayOAuthClient, SearchQuery
from buscai.search.ebay_auth import EBAY_TOKEN_URL
from buscai.search.ebay_backend import EBAY_BROWSE_ITEM_URL, EBAY_BROWSE_SEARCH_URL

GEMINI = "https://generativelanguage.googleapis.com/v1beta/models/gemini-test:generateContent"
ITEM = EBAY_BROWSE_ITEM_URL.format(item_id="v1%7C123%7C0")


def client(budget, handler):
    return httpx.Client(
        transport=PilotTransport(budget, mock=httpx.MockTransport(handler)), trust_env=False, follow_redirects=True
    )


def test_shared_budget_counts_sdk_retries_and_blocks_other_clients():
    budget = PilotBudget(total=2)
    sends = []

    def respond(request):
        sends.append(request.url.host)
        return httpx.Response(503 if len(sends) == 1 else 200, json={"candidates": []})

    with client(budget, respond) as http, client(budget, respond) as other:
        options = types.HttpOptions(
            httpx_client=http, retry_options=types.HttpRetryOptions(attempts=2, initial_delay=0.001)
        )
        with genai.Client(api_key="mock", http_options=options) as sdk:
            sdk.models.generate_content(model="gemini-test", contents="offline")
        with pytest.raises(PilotStopped):
            other.get(ITEM)
    assert len(sends) == 2
    assert budget.counts() == {"gemini": 2}


def test_ebay_401_then_503_reuses_refreshed_token():
    budget = PilotBudget()
    statuses = iter([401, 503, 200])

    def respond(request):
        if request.method == "POST":
            return httpx.Response(200, json={"access_token": "mock", "expires_in": 7200})
        return httpx.Response(next(statuses), json={"total": 0, "itemSummaries": []})

    with client(budget, respond) as http:
        oauth = EbayOAuthClient(client_id="mock", client_secret="mock", http_client=http)
        backend = EbayLiveBackend(oauth_client=oauth, http_client=http, sleep=lambda _: None)
        assert backend.search(SearchQuery(query_text="notebook")).calls_used == 3
    assert budget.counts() == {"oauth": 2, "search": 3}


@pytest.mark.parametrize("method,url,cap", [
    ("GET", EBAY_BROWSE_SEARCH_URL, 3), ("GET", ITEM, 10), ("GET", BCB_PTAX_OLINDA_URL, 1),
    ("POST", EBAY_TOKEN_URL, 2), ("POST", GEMINI, 8), ("GET", "https://example.org/", 0),
    ("POST", EBAY_BROWSE_SEARCH_URL, 0), ("GET", ITEM.replace("https:", "http:"), 0),
])
def test_parallel_senders_stop_before_excess_dispatch(method, url, cap):
    budget = PilotBudget()
    sent = []

    def respond(request):
        sent.append(1)
        return httpx.Response(200)

    with client(budget, respond) as http:
        def attempt(_):
            try:
                http.request(method, url)
            except PilotStopped:
                return False
            return True

        with ThreadPoolExecutor(max_workers=4) as pool:
            assert sum(pool.map(attempt, range(15))) == cap
        with pytest.raises(PilotStopped):
            http.post(GEMINI)
    assert len(sent) == sum(budget.counts().values()) == cap


def test_timeout_redirect_and_429_are_charged_and_stop_the_run():
    budget = PilotBudget()
    sent = []

    def respond(request):
        sent.append(1)
        if len(sent) == 1:
            raise httpx.ReadTimeout("mock timeout")
        if len(sent) == 2:
            return httpx.Response(307, headers={"Location": ITEM})
        return httpx.Response(429, headers={"Retry-After": "1"})

    with client(budget, respond) as http:
        with pytest.raises(httpx.ReadTimeout):
            http.get(ITEM)
        with pytest.raises(PilotStopped, match="429"):
            http.get(ITEM)
        with pytest.raises(PilotStopped):
            http.post(GEMINI)
    assert len(sent) == 3
    assert budget.counts() == {"getItem": 3}


def test_swallowed_stop_remains_visible_after_ptax_fallback():
    from decimal import Decimal

    from buscai.pricing.currency import BcbPtaxExchangeRateProvider, FixedEnvExchangeRateProvider

    budget = PilotBudget()
    with client(budget, lambda req: httpx.Response(429)) as http:
        provider = BcbPtaxExchangeRateProvider(
            fallback_provider=FixedEnvExchangeRateProvider(rate=Decimal("5")), http_client=http,
        )
        provider.get_usd_brl_rate()
        assert budget.stopped and budget.reason == "HTTP 429"
        with pytest.raises(PilotStopped, match="429"):
            budget.check()
        with pytest.raises(PilotStopped, match="429"):
            http.post(GEMINI)
    assert budget.counts() == {"ptax": 1}


def test_unmanaged_http_is_blocked_even_if_caller_swallows_error():
    budget = PilotBudget()
    sent = []
    with client(budget, lambda req: httpx.Response(200)) as managed, httpx.Client(
        transport=httpx.MockTransport(lambda req: sent.append(req))
    ) as unmanaged:
        with pytest.raises(PilotStopped, match="Unmanaged"):
            with budget.guarded_turn():
                managed.get(ITEM)
                try:
                    unmanaged.get(ITEM)
                except Exception:
                    pass
        with pytest.raises(PilotStopped, match="Unmanaged"):
            managed.post(GEMINI)
    assert not sent and budget.counts() == {"getItem": 1}
