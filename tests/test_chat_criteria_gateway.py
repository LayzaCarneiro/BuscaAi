"""VAL-12.3B offline tests across the UI gateway, planner and local advisor."""

from __future__ import annotations

import ast
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from threading import Event
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from buscai.api import create_app
from buscai.app.service import agent_gateway as gateway
from buscai.app.service.chat_state import ChatState, ResultDetails, value
from buscai.config import load_settings
from buscai.orchestration import OrchestrationDependencies, SearchOrchestrator
from buscai.pricing import CurrencyConverter, FixedEnvExchangeRateProvider
from buscai.ranking.pipeline import RankingPipeline
from buscai.search.ebay_auth import EbayOAuthClient
from buscai.search.ebay_backend import EbayLiveBackend
from buscai.search.models import Candidate
from buscai.search.query_builder import QueryBuilder
from buscai.search.quota import QuotaGuard, RequestCallBudget
from buscai.semantic.embeddings import DeterministicStubEmbeddingProvider, EmbeddingService
from buscai.semantic.pipeline import SemanticSearchProcessor
from buscai.validation.pipeline import ValidationPipeline
from userintent import IntentExtractor, PriceConstraint, UserIntent

API = {
    "BUSCAAI_UI_MODE": "api",
    "BUSCAAI_API_URL": "http://testserver",
    "BUSCAAI_UI_API_KEY": "synthetic_ui_fixture_key",
}
DIRECT = {
    "BUSCAAI_UI_MODE": "direct",
    "EBAY_CLIENT_ID": "synthetic_client_id",
    "EBAY_CLIENT_SECRET": "synthetic_client_secret",
    "GEMINI_API_KEY": "synthetic_gemini_key",
}


def no_external(*args, **kwargs):
    pytest.fail("A local action attempted an external operation")


@pytest.fixture
def api_search(monkeypatch, request):
    calls = Counter()
    intents = []
    converter = CurrencyConverter(FixedEnvExchangeRateProvider(rate=Decimal("5.50")))

    class RecordingPlanner(QueryBuilder):
        def build(self, intent, **kwargs):
            intents.append(intent)
            return super().build(intent, **kwargs)

    def generate(**kwargs):
        calls["gemini_attempt"] += 1
        if hasattr(request, "param"):
            return SimpleNamespace(parsed=request.param)
        # Disagree with the user to exercise reconciliation at the actual planner.
        return SimpleNamespace(parsed=UserIntent(
            query="shopping request", category="smartphone", brands=["Lenovo"],
            price=PriceConstraint(currency="BRL", max_price=4000, is_hard_constraint=True),
            preferred_features=["16 GB de RAM"],
        ))

    def provider(request):
        if request.method == "POST":
            calls["oauth_attempt"] += 1
            return httpx.Response(200, json={"access_token": "sample", "expires_in": 7200})
        assert request.url.path.endswith("/search")
        calls["browse_attempt"] += 1
        return httpx.Response(200, json={"total": 0, "itemSummaries": []})

    class CountedBackend(EbayLiveBackend):
        def search(self, *args, **kwargs):
            calls["browse_logical"] += 1
            return super().search(*args, **kwargs)

    with httpx.Client(transport=httpx.MockTransport(provider)) as ebay_http:
        oauth = EbayOAuthClient(client_id="stub", client_secret="stub", http_client=ebay_http)
        quota = QuotaGuard()
        backend = CountedBackend(oauth_client=oauth, quota_guard=quota, http_client=ebay_http, max_retries=0)
        model = SimpleNamespace(models=SimpleNamespace(generate_content=generate))
        dependencies = OrchestrationDependencies(
            extractor=IntentExtractor(model="offline", client=model),
            query_builder=RecordingPlanner(currency_converter=converter),
            search_backend=backend,
            semantic_processor=SemanticSearchProcessor(EmbeddingService(DeterministicStubEmbeddingProvider())),
            validation_pipeline=ValidationPipeline(currency_converter=converter),
            ranking_pipeline=RankingPipeline(converter=converter),
            quota_guard=quota,
        )
        app = create_app(
            settings=load_settings(environ={"BUSCAAI_API_KEYS": API["BUSCAAI_UI_API_KEY"]}),
            orchestrator=SearchOrchestrator(dependencies), preload_embeddings=False,
        )
        direct = SearchOrchestrator(replace(
            dependencies, extractor=gateway._DirectChatExtractor(model="offline", client=model),
        ))
        monkeypatch.setattr(gateway._DIRECT_RUNTIME, "get_or_create", lambda *a, **kw: (direct, converter))
        with TestClient(app) as client:
            yield client, calls, intents


def send(message, state, *, env=None, client=None, **kwargs):
    return gateway.ask_agent(
        message, state=state, environ=env or (DIRECT if state.mode == "direct" else API), http_client=client,
        genai_client=SimpleNamespace(models=SimpleNamespace(generate_content=no_external)), **kwargs,
    )


def test_pending_and_completed_search_actions_with_direct_planner(api_search):
    client, counts, intents = api_search
    state = ChatState("direct")
    assert send("Quero um notebook", state, client=client).kind == "clarification"
    assert state.pending.reason == "criteria"
    assert not counts
    assert send("Vou programar, até 4000, 16 GB obrigatórios", state, client=client).kind == "no_results"
    assert state.pending is None
    assert state.completed.facts["feature:ram"].turn == 2
    assert intents[-1].category == "notebook"
    assert intents[-1].required_features == ["16GB RAM"]
    assert intents[-1].preferred_features == []
    assert intents[-1].price.max_price == 4000
    assert counts == {"gemini_attempt": 1, "browse_logical": 2, "browse_attempt": 2, "oauth_attempt": 1}

    before = counts.copy()
    assert send("Prefiro Lenovo", state, client=client).kind == "updated"
    assert state.facts["brand:lenovo"].criterion.kind == "preference"
    assert send("Posso ir até 4500", state, client=client).kind == "updated"
    assert value(state.facts, "ceiling") == Decimal(4500)
    assert value(state.completed.facts, "ceiling") == Decimal(4000)
    assert send("Não precisa ser Lenovo", state, client=client).kind == "updated"
    assert state.facts["brand:lenovo"].criterion.kind == "waiver"
    assert send("Não quero Lenovo", state, client=client).kind == "updated"
    assert state.facts["brand:lenovo"].criterion.kind == "exclusion"
    assert send("Sem limite de orçamento", state, client=client).kind == "updated"
    assert value(state.facts, "ceiling") is None
    assert counts == before

    # The explicit waiver supersedes the cap without discarding RAM from its source.
    assert send("Busque agora", state, client=client).kind == "no_results"
    assert intents[-1].price.max_price is None
    assert intents[-1].required_features == ["16GB RAM"]
    assert intents[-1].excluded_brands == ["lenovo"]
    assert not intents[-1].brands
    assert counts["browse_logical"] == 4
    assert counts["oauth_attempt"] == 1


@pytest.mark.parametrize(("update", "min_price", "max_price"), [
    ("Até 4500", None, 4500),
    ("Até 3200", None, 3200),
    ("Sem limite de orçamento", None, None),
    ("A partir de 4800", 4800, None),
])
def test_budget_replacement_before_planner(api_search, update, min_price, max_price):
    client, calls, intents = api_search
    state = ChatState("direct")
    assert send("Notebook para estudar, 16 GB obrigatórios", state, client=client).kind == "no_results"
    assert send("Até 4000", state, client=client).kind == "updated"
    assert send(update, state, client=client).kind == "updated"
    assert calls["browse_logical"] == 2
    assert send("Refaça a busca", state, client=client).kind == "no_results"
    assert (intents[-1].price.min_price, intents[-1].price.max_price) == (min_price, max_price)
    assert intents[-1].required_features == ["16GB RAM"]
    assert calls["browse_logical"] == 4


@pytest.mark.parametrize("history_limit", [0, 2])
def test_pruned_category_and_requirement_stop_before_executor(api_search, history_limit):
    client, calls, _ = api_search
    env = {**DIRECT, "BUSCAAI_CHAT_MAX_HISTORY_MESSAGES": str(history_limit)}
    state = ChatState("direct")
    assert send("Notebook até 4000, 16 GB obrigatórios", state, env=env, client=client).kind == "no_results"
    assert send("Prefiro Lenovo", state, env=env, client=client).kind == "updated"
    before = calls.copy()
    assert send("Refaça a busca", state, env=env, client=client).kind == "clarification"
    assert calls == before


def test_explicit_waivers_and_adjust_only_while_pending(api_search):
    client, calls, intents = api_search
    state = ChatState("direct")
    assert send("Quero um notebook", state, client=client).kind == "clarification"
    assert send("Apenas ajuste para até 4000", state, client=client).kind == "updated"
    assert not calls
    assert send("Não tenho preferência de marca nem orçamento, procure agora", state, client=client).kind == "no_results"
    assert not intents[-1].brands
    assert intents[-1].price.max_price is None


def test_same_turn_ui_control_conflicts_and_inherited_values(monkeypatch):
    captured = []

    def search(request, **kwargs):
        captured.append(request)
        return gateway.AgentReply("no_results", mode="api")

    monkeypatch.setattr(gateway, "_call_http_api", search)
    state = ChatState("api")
    assert send(
        "Notebook para estudar até 4000, perfil de estudos", state,
        profile_id="best_value", profile_changed=True,
    ).kind == "clarification"
    assert send(
        "Notebook para estudar até 4000", state, budget_brl=Decimal(4500), budget_changed=True,
    ).kind == "clarification"
    assert not state.facts and not captured
    assert send(
        "Notebook para estudar até 4000, perfil de estudos", state,
        budget_brl=Decimal(4500), profile_id="best_value",
    ).kind == "no_results"
    assert captured[-1].budget_brl is None
    assert captured[-1].profile_id == "study"
    assert send("Priorize desempenho", state, profile_id="study").kind == "updated"
    assert send("Refaça a busca", state).kind == "clarification"
    assert send("Refaça a busca de notebook para estudar", state).kind == "no_results"
    assert captured[-1].profile_id == "best_performance"


def test_unsupported_requirement_stops_before_browse(api_search):
    client, calls, _ = api_search
    state = ChatState("api")
    result = send("Notebook para estudar, até 4000, certificação militar obrigatória", state, client=client)
    assert result.kind == "clarification"
    assert not calls


@pytest.mark.parametrize(("message", "key", "expected"), [
    ("Notebook com SSD 512GB obrigatório", "feature:ssd", "512GB SSD"),
    ("Notebook entre R$ 2000 e R$ 4000", "floor", Decimal(2000)),
    ("Notebook para estudar, não precisa ser novo", "condition", None),
])
def test_unsupported_turn_does_not_poison_valid_reformulation(api_search, message, key, expected):
    client, calls, _ = api_search
    state = ChatState("direct")
    assert send("Notebook para estudar, certificação militar obrigatória", state, client=client).kind == "clarification"
    assert not state.facts and not state.history and not calls
    assert send(message, state, client=client).kind == "no_results"
    assert key in state.facts and value(state.facts, key) == expected


@pytest.mark.parametrize("clause", [
    "Não precisa de 16GB de RAM", "Não faço questão de 16GB de RAM",
    "Não preciso de 16GB RAM", "16GB RAM se possível",
])
def test_ram_waivers_and_preferences_never_become_requirements(api_search, clause):
    client, _, intents = api_search
    state = ChatState("direct")
    assert send(f"Notebook para estudar, {clause}", state, client=client).kind == "no_results"
    assert not intents[-1].required_features
    assert bool(intents[-1].preferred_features) == ("possível" in clause)



@pytest.mark.parametrize(("clause", "feature", "field"), [
    ("nao quero com tela OLED", "oled", "excluded_features"),
    ("nao aceito com tela OLED", "oled", "excluded_features"),
    ("nao quero notebook com tela OLED", "oled", "excluded_features"),
    ("nao quero com Thunderbolt", "thunderbolt", "excluded_features"),
    ("nao quero com SSD", "ssd", "excluded_features"),
    ("nao quero com Bluetooth", "bluetooth", "excluded_features"),
    ("nao quero com 16GB de RAM", "16GB RAM", "excluded_features"),
    ("prefiro com tela OLED", "oled", "preferred_features"),
    ("de preferencia com tela OLED", "oled", "preferred_features"),
    ("idealmente com tela IPS", "ips", "preferred_features"),
    ("prefiro com painel IPS", "ips", "preferred_features"),
    ("prefiro tela OLED", "oled", "preferred_features"),
    ("prefiro painel IPS", "ips", "preferred_features"),
    ("nao quero tela OLED", "oled", "excluded_features"),
    ("prefiro notebook com tela OLED", "oled", "preferred_features"),
    ("nao precisa ser com tela OLED", "oled", None),
    ("nao precisa vir com Thunderbolt", "thunderbolt", None),
    ("dispenso notebook com tela OLED", "oled", None),
    ("com tela OLED", "oled", "required_features"),
    ("nao quero um notebook com tela OLED", "oled", "excluded_features"),
    ("nao aceito um notebook com tela OLED", "oled", "excluded_features"),
    ("dispenso um notebook com tela OLED", "oled", None),
    ("prefiro um notebook com tela OLED", "oled", "preferred_features"),
    ("gostaria de um notebook com tela OLED", "oled", "preferred_features"),
    ("nao quero um notebook com 16GB de RAM", "16GB RAM", "excluded_features"),
    ("nao quero tablet com tela OLED", "oled", "excluded_features"),
    ("prefiro esse tablet com tela OLED", "oled", "preferred_features"),
])
def test_feature_connector_preserves_explicit_operator_at_planner(api_search, clause, feature, field):
    client, _, intents = api_search
    state = ChatState("direct")
    category = "Tablet" if "tablet" in clause else "Notebook"
    assert send(f"{category} para estudar, {clause}", state, client=client).kind == "no_results"
    for name in ("required_features", "excluded_features", "preferred_features"):
        assert (feature in getattr(intents[-1], name)) == (name == field)



@pytest.mark.parametrize("clause", [
    "nao quero que venha com tela OLED",
    "nao quero modelo com tela OLED",
    "nao quero notebook gamer com tela OLED",
    "prefiro que venha com tela OLED",
    "dispenso que venha com tela OLED",
    "nao faco questao que venha com tela OLED",
    "abro mao com tela OLED",
    "nao gostaria de um notebook com tela OLED",
    "nao prefiro um notebook com tela OLED",
    "nao quero que venha com 16GB de RAM",
    "nao quero com tela OLED e modelo com Bluetooth",
    "nao quero Dell com tela OLED",
    "nao quero Acer com 8GB de RAM",
    "dispenso Dell com tela OLED",
    "nao quero com tela OLED e com 8GB de RAM",
    "prefiro com tela IPS e com 16GB de RAM",
    "dispenso com tela OLED e com Bluetooth",
    "prefiro Dell com modelo com tela OLED",
    "nao quero com tela OLED e com modelo com Bluetooth",
    "nao prefiro Dell",
    "nao gostaria de Dell",
    "prefiro nao ter tela OLED",
    "prefiro nao ter painel IPS",
    "nao aceito Dell por menos de 4000 com tela OLED",
    "dispenso com tela OLED e com 16GB de RAM obrigatorio",
])
def test_unresolved_feature_operator_asks_before_providers(api_search, clause):
    client, calls, intents = api_search
    state = ChatState("direct")
    assert send(f"Notebook para estudar, {clause}", state, client=client).kind == "clarification"
    assert not calls and not intents



@pytest.mark.parametrize(("message", "feature", "field"), [
    ("Notebook por menos de 4000 com 16GB de RAM", "16GB RAM", "required_features"),
    ("Notebook por menos de 4000 com 16GB RAM obrigatorio", "16GB RAM", "required_features"),
    ("Notebook por menos de 4000 com 16GB RAM se possivel", "16GB RAM", "preferred_features"),
    ("Notebook sem teto com 16GB de RAM", "16GB RAM", "required_features"),
    ("Notebook sem limite com tela OLED", "oled", "required_features"),
    ("Notebook sem preferencia de marca com 16GB de RAM", "16GB RAM", "required_features"),
    ("Notebook idealmente ate 4000 com 16GB de RAM", "16GB RAM", "required_features"),
    ("Notebook de preferencia ate 4000 com tela IPS", "ips", "required_features"),
    ("Gostaria de um monitor 4K", "4k", "preferred_features"),
    ("Prefiro monitor 4K", "4k", "preferred_features"),
    ("Prefiro um monitor 4K", "4k", "preferred_features"),
    ("Gostaria de um notebook 16GB de RAM", "16GB RAM", "preferred_features"),
    ("Notebook sem tela OLED e com 16GB de RAM", "16GB RAM", "required_features"),
    ("Notebook para estudar, prefiro Dell com 16GB de RAM", "16GB RAM", "required_features"),
    ("Notebook preferencialmente com tela OLED", "oled", "preferred_features"),
])
def test_feature_operator_is_scoped_to_its_own_criterion(api_search, message, feature, field):
    client, calls, intents = api_search
    assert send(message, ChatState("direct"), client=client).kind == "no_results"
    assert calls["browse_attempt"] and intents
    assert feature in getattr(intents[-1], field)
    if message.startswith("Notebook por menos de"):
        assert intents[-1].price.max_price == 4000
        assert not intents[-1].price.max_inclusive
    if message.startswith("Notebook sem tela"):
        assert "oled" in intents[-1].excluded_features


@pytest.mark.parametrize(("clause", "low", "high", "hard", "feature"), [
    ("de pelo menos 2000 com 16GB de RAM", 2000, None, True, "16GB RAM"),
    ("por pelo menos 2000 com tela OLED", 2000, None, True, "oled"),
    ("idealmente a partir de 2000 com 16GB de RAM", 2000, None, False, "16GB RAM"),
    ("de preferencia acima de 2000 com tela IPS", 2000, None, False, "ips"),
    ("idealmente entre 2000 e 4000 com 16GB de RAM", 2000, 4000, False, "16GB RAM"),
    ("de preferencia entre 2000 e 4000 com tela IPS", 2000, 4000, False, "ips"),
    ("preferencialmente entre 2.000 e 4.000,00 com tela IPS", 2000, 4000, False, "ips"),
    ("de preferencia por menos de 4000 com 16GB de RAM", None, 4000, False, "16GB RAM"),
    ("idealmente por ate 4000 com 16GB de RAM", None, 4000, False, "16GB RAM"),
    ("de preferencia com orcamento de 4000 com 16GB de RAM", None, 4000, False, "16GB RAM"),
])
@pytest.mark.parametrize("api_search", [UserIntent(query="notebook", category="notebook")], indirect=True)
def test_scoped_price_at_planner(api_search, clause, low, high, hard, feature):
    client, _, intents = api_search
    assert send(f"Notebook {clause}", ChatState("direct"), client=client).kind == "no_results"
    intent = intents[-1]
    assert intent.required_features == [feature]
    assert (intent.price.min_price, intent.price.max_price) == (low, high)
    assert intent.price.is_hard_constraint is hard
    assert intent.price.min_inclusive == ("acima de" not in clause)
    assert intent.price.max_inclusive == ("menos de" not in clause)


@pytest.mark.parametrize(("clause", "first", "second", "optional"), [
    ("prefiro Dell por menos de 4000 com 16GB de RAM", "dell", "16GB RAM", False),
    ("prefiro Dell por menos de 4000 reais com 16GB de RAM", "dell", "16GB RAM", False),
    ("prefiro Dell de ate 4000 com 16GB de RAM", "dell", "16GB RAM", False),
    ("sem tela OLED ate 4000 reais com 16GB de RAM", "oled", "16GB RAM", False),
    ("sem tela OLED ate 4000 com 16GB de RAM", "oled", "16GB RAM", False),
    ("sem tela OLED com 16GB de RAM", "oled", "16GB RAM", False),
    ("sem tela OLED e 16GB de RAM obrigatorio", "oled", "16GB RAM", False),
    ("sem tela OLED e 16GB de RAM se possivel", "oled", "16GB RAM", True),
    ("prefiro Dell e 16GB de RAM obrigatorio", "dell", "16GB RAM", False),
    ("sem Bluetooth e tela IPS obrigatoria", "bluetooth", "ips", False),
])
def test_independent_targets_at_planner(api_search, clause, first, second, optional):
    client, _, intents = api_search
    assert send(f"Notebook {clause}", ChatState("direct"), client=client).kind == "no_results"
    intent = intents[-1]
    assert first in (intent.preferred_features if first == "dell" else intent.excluded_features)
    assert intent.required_features == ([] if optional else [second])
    assert (second in intent.preferred_features) == optional
    if "4000" in clause:
        assert intent.price.max_price == 4000
        assert intent.price.max_inclusive == ("menos de" not in clause)


@pytest.mark.parametrize("waiver", [
    "dispenso tela OLED", "nao faco questao de tela OLED", "nao preciso mais de tela OLED",
    "dispenso painel OLED",
])
def test_display_waiver_removes_prior_requirement_at_planner(api_search, waiver):
    client, calls, intents = api_search
    state = ChatState("direct")
    assert send("Notebook para estudar com tela OLED", state, client=client).kind == "no_results"
    assert intents[-1].required_features == ["oled"]
    calls.clear()
    intents.clear()
    assert send(waiver, state, client=client).kind == "updated"
    assert state.facts["feature:oled"].criterion.kind == "waiver"
    # The original category and use shared a turn with the revoked requirement.
    assert send("Refaça a busca", state, client=client).kind == "clarification"
    assert not calls and not intents
    assert send("Refaça a busca de notebook para estudar", state, client=client).kind == "no_results"
    intent = intents[-1]
    assert "oled" not in intent.required_features + intent.preferred_features + intent.excluded_features


@pytest.mark.parametrize("marker", ["nao quero", "nao aceito", "dispenso", "prefiro", "nao prefiro"])
@pytest.mark.parametrize("price", [
    "acima de 4000", "mais de 4000 reais", "por menos de 2000", "entre 2000 e 4000", "R$ 4000",
])
@pytest.mark.parametrize("connector", ["com", "e com"])
@pytest.mark.parametrize("feature", ["16 GB de RAM", "512 GB de SSD", "120 Hz", "tela OLED"])
def test_ambiguous_price_operator_blocks_providers(api_search, marker, price, connector, feature):
    client, calls, intents = api_search
    message = f"Notebook para estudar, {marker} {price} {connector} {feature}"
    assert send(message, ChatState("direct"), client=client).kind == "clarification"
    assert not calls and not intents


@pytest.mark.parametrize("api_search", [UserIntent(query="notebook", category="notebook")], indirect=True)
@pytest.mark.parametrize("marker", ["", "idealmente", "de preferencia de"])
@pytest.mark.parametrize(("price", "low", "high"), [
    ("pelo menos 2000", 2000, None), ("ate 4000 reais", None, 4000),
    ("entre 2000 e 4000 reais", 2000, 4000), ("4000 reais", None, 4000),
])
@pytest.mark.parametrize("connector", ["com", "e com"])
@pytest.mark.parametrize(("unit", "expected"), [
    ("16 GB de RAM", "16GB RAM"), ("512 GB de SSD", "512GB SSD"), ("120 Hz", "120 hz"),
])
def test_price_and_quantity_scopes_at_planner(api_search, marker, price, low, high, connector, unit, expected):
    client, _, intents = api_search
    message = f"Notebook para estudar {marker} {price} {connector} no minimo {unit}"
    assert send(message, ChatState("direct"), client=client).kind == "no_results"
    intent = intents[-1]
    assert intent.required_features == [expected]
    assert not intent.excluded_features and not intent.preferred_features
    assert (intent.price.min_price, intent.price.max_price) == (low, high)
    assert intent.price.is_hard_constraint == (not marker)


@pytest.mark.parametrize("api_search", [UserIntent(query="notebook", category="notebook")], indirect=True)
@pytest.mark.parametrize(("clause", "field", "expected"), [
    ("com a partir de 16 GB de RAM", "required_features", "16GB RAM"),
    ("com acima de 16 GB de RAM", "required_features", "16GB RAM"),
    ("com ate 16 GB de RAM", "required_features", "16GB RAM"),
    ("com tela de pelo menos 120 Hz", "required_features", "120 hz"),
    ("prefiro com no minimo 512 GB de SSD", "preferred_features", "512GB SSD"),
    ("nao quero com no minimo 16 GB de RAM", "excluded_features", "16GB RAM"),
    ("com pelo menos 1 TB de SSD", "required_features", "1TB SSD"),
    ("com no minimo 120Hz", "required_features", "120hz"),
])
def test_quantity_never_becomes_price(api_search, clause, field, expected):
    client, _, intents = api_search
    assert send(f"Notebook para estudar {clause}", ChatState("direct"), client=client).kind == "no_results"
    intent = intents[-1]
    assert getattr(intent, field) == [expected]
    assert intent.price.min_price is None and intent.price.max_price is None


@pytest.mark.parametrize("clause", [
    "com menos de 16 GB de RAM", "com abaixo de 512 GB de SSD", "com entre 60 e 120 Hz",
    "nao prefiro um notebook Dell", "nao gostaria de um notebook Dell", "nao prefiro da Dell",
    "nao quero acima de 4000", "dispenso entre 2000 e 4000 reais",
])
def test_ambiguous_quantity_or_polarity_blocks_providers(api_search, clause):
    client, calls, intents = api_search
    assert send(f"Notebook para estudar, {clause}", ChatState("direct"), client=client).kind == "clarification"
    assert not calls and not intents


@pytest.mark.parametrize(("message", "brand"), [
    ("Gostaria de um notebook Dell para estudar", "dell"),
    ("Prefiro um notebook Dell para estudar", "dell"),
    ("Notebook para estudar, prefiro um Dell", "dell"),
    ("Notebook para estudar, prefiro da Dell", "dell"),
    ("Notebook para estudar, de preferencia da Dell", "dell"),
    ("Notebook para estudar, idealmente da Lenovo", "lenovo"),
    ("Notebook para estudar, prefiro marca Dell", "dell"),
    ("Notebook para estudar, prefiro da marca Dell", "dell"),
])
def test_brand_preference_with_product_or_article(api_search, message, brand):
    client, _, intents = api_search
    assert send(message, ChatState("direct"), client=client).kind == "no_results"
    intent = intents[-1]
    assert brand in intent.preferred_features
    assert brand not in intent.brands + intent.excluded_brands + intent.required_features


@pytest.mark.parametrize("clause", ["nao quero um notebook Dell", "nao aceito da marca Dell"])
def test_brand_link_keeps_exclusion(api_search, clause):
    client, _, intents = api_search
    assert send(f"Notebook para estudar, {clause}", ChatState("direct"), client=client).kind == "no_results"
    assert intents[-1].excluded_brands == ["dell"]
    assert "dell" not in intents[-1].brands + intents[-1].preferred_features


@pytest.mark.parametrize("api_search", [UserIntent(query="produto", category="notebook")], indirect=True)
@pytest.mark.parametrize(("description", "category", "cap"), [
    ("Controle sem fio", "controle sem fio", 300),
    ("Fone sem fio", "fone de ouvido", 500),
    ("Fone de ouvido sem fio", "fone de ouvido", 500),
    ("Mouse sem fio", "mouse", 300),
    ("Teclado sem fio", "teclado", 400),
    ("Gostaria de um notebook", "notebook", 4000),
    ("Ola, gostaria de um notebook para estudar", "notebook", 4000),
    ("Gostaria de um celular", "smartphone", 2000),
    ("Gostaria de um monitor", "monitor", 1500),
    ("Gostaria de uma cafeteira", "cafeteira", 2000),
    ("Prefiro um notebook para estudar", "notebook", 4000),
    ("Prefiro um tenis", "tenis", 500),
    ("Idealmente um notebook", "notebook", 4000),
    ("De preferencia um notebook", "notebook", 4000),
    ("Notebook com pelo menos 15 polegadas", "notebook", 4000),
    ("Notebook com pelo menos 10 horas de bateria", "notebook", 4000),
    ("Notebook com menos de 2 kg", "notebook", 4000),
])
@pytest.mark.parametrize("price_link", ["ate", "por R$"])
def test_description_ends_before_price(api_search, description, category, cap, price_link):
    client, _, intents = api_search
    message = f"{description} {price_link} {cap}"
    assert send(message, ChatState("direct"), client=client).kind == "no_results"
    intent = intents[-1]
    assert intent.category == category
    assert (intent.price.min_price, intent.price.max_price) == (None, cap)
    assert intent.price.is_hard_constraint
    assert not intent.excluded_features and not intent.excluded_brands


@pytest.mark.parametrize("api_search", [
    UserIntent(query="notebook", category="notebook", brands=["Lenovo"]),
], indirect=True)
@pytest.mark.parametrize(("clause", "low", "high"), [
    ("Gostaria de um notebook para estudar entre 2000 e 4000", 2000, 4000),
    ("Gostaria de um notebook para estudar sem limite de orcamento", None, None),
    ("Gostaria de um notebook para estudar de qualquer marca", None, None),
    ("Notebook para estudar, nao tenho preferencia por marca ate 4000", None, 4000),
    ("Notebook para estudar, nao tenho preferencia nenhuma de marca ate 4000", None, 4000),
    ("Notebook para estudar, sem preferencia por marca ate 4000", None, 4000),
    ("Notebook para estudar, quero pagar ate 4000", None, 4000),
    ("Notebook para estudar, quero gastar ate 4000", None, 4000),
    ("Notebook para estudar, nao quero gastar mais de 4000", None, 4000),
])
def test_product_opening_with_boundary_at_planner(api_search, clause, low, high):
    client, _, intents = api_search
    state = ChatState("direct")
    assert send(clause, state, client=client).kind == "no_results"
    intent = intents[-1]
    assert (intent.price.min_price, intent.price.max_price) == (low, high)
    if "sem limite" in clause:
        assert state.facts["ceiling"].criterion.kind == "waiver"
    if "marca" in clause:
        assert state.facts["brand:*"].criterion.kind == "waiver"
        assert not intent.brands


@pytest.mark.parametrize("prefix", [
    "Gostaria de um notebook", "Notebook com pelo menos 15 polegadas", "Prefiro um notebook",
])
def test_product_operator_does_not_cross_price(api_search, prefix):
    client, _, intents = api_search
    assert send(f"{prefix} ate 4000 com 16 GB de RAM", ChatState("direct"), client=client).kind == "no_results"
    assert intents[-1].required_features == ["16GB RAM"]
    assert not intents[-1].preferred_features and not intents[-1].excluded_features


@pytest.mark.parametrize("operator", [
    "gostaria de", "gostaria de pagar", "prefiro gastar", "nao quero pagar", "nao aceito gastar",
    "dispenso pagar", "nao gostaria de", "prefiro nao gastar", "nao quero", "dispenso",
])
@pytest.mark.parametrize("price", ["acima de 2000", "entre 2000 e 4000", "por R$ 4000"])
def test_operator_without_product_blocks_price(api_search, operator, price):
    client, calls, intents = api_search
    message = f"Notebook para estudar, {operator} {price} com 16 GB de RAM"
    assert send(message, ChatState("direct"), client=client).kind == "clarification"
    assert not calls and not intents


@pytest.mark.parametrize("api_search", [UserIntent(query="notebook", category="notebook")], indirect=True)
@pytest.mark.parametrize("brand", ["Dell", "Lenovo"])
@pytest.mark.parametrize("requirement", ["exigencia de", "exigencia da marca", "exijo", "somente"])
@pytest.mark.parametrize("price", ["", " ate 4000"])
def test_brand_requirement_survives_link_and_budget(api_search, brand, requirement, price):
    client, _, intents = api_search
    message = f"Notebook para estudar, {requirement} {brand}{price}"
    assert send(message, ChatState("direct"), client=client).kind == "no_results"
    intent = intents[-1]
    assert intent.brands == [brand.lower()]
    assert not intent.excluded_brands and not intent.preferred_features
    assert intent.price.max_price == (4000 if price else None)


@pytest.mark.parametrize(("required", "waiver", "key", "expected"), [
    ("exijo Dell", "nao tenho exigencia da marca Dell", "brand:dell", "dell"),
    ("exijo Dell", "nao tenho exigencia de marca Dell", "brand:dell", "dell"),
    ("exijo Dell", "nao tenho exigencia de Dell", "brand:dell", "dell"),
    ("exijo Dell", "nao exijo a marca Dell", "brand:dell", "dell"),
    ("exijo Dell", "nao exijo marca Dell", "brand:dell", "dell"),
    ("exijo Dell", "nao exijo Dell", "brand:dell", "dell"),
    ("exijo tela OLED", "nao exijo tela OLED", "feature:oled", "oled"),
    ("exijo tela OLED", "nao tenho exigencia de tela OLED", "feature:oled", "oled"),
    ("tem que ter 16 GB de RAM", "nao tem que ter 16 GB de RAM", "feature:ram", "16GB RAM"),
])
def test_negated_requirement_releases_previous_target(api_search, required, waiver, key, expected):
    client, calls, intents = api_search
    state = ChatState("direct")
    assert send("Notebook para estudar", state, client=client).kind == "no_results"
    assert send(required, state, client=client).kind == "updated"
    assert send("Refaça a busca", state, client=client).kind == "no_results"
    assert expected in intents[-1].brands + intents[-1].required_features
    calls.clear()
    intents.clear()
    assert send(waiver, state, client=client).kind == "updated"
    assert state.facts[key].criterion.kind == "waiver"
    assert not calls and not intents
    assert send("Refaça a busca", state, client=client).kind == "no_results"
    intent = intents[-1]
    assert expected not in intent.brands + intent.required_features + intent.preferred_features
    assert expected not in intent.excluded_brands + intent.excluded_features


@pytest.mark.parametrize("operator", ["nao somente", "nao so", "nao apenas", "nao quero somente"])
@pytest.mark.parametrize("target", ["a marca Dell", "da marca Dell", "Dell", "16 GB de RAM", "tela OLED"])
@pytest.mark.parametrize("price", ["", " ate 4000"])
def test_unresolved_negated_requirement_blocks_search(api_search, operator, target, price):
    client, calls, intents = api_search
    message = f"Notebook para estudar, {operator} {target}{price}"
    assert send(message, ChatState("direct"), client=client).kind == "clarification"
    assert not calls and not intents


@pytest.mark.parametrize("link", [
    "quanto a", "em relacao a", "especifica de", "sobre", "alguma de", "por", "de",
])
@pytest.mark.parametrize("price", ["", " ate 3500"])
def test_global_brand_waiver_reaches_planner_after_requirement(api_search, link, price):
    client, _, intents = api_search
    state = ChatState("direct")
    assert send("Notebook para estudar", state, client=client).kind == "no_results"
    assert send("Somente Lenovo", state, client=client).kind == "updated"
    assert send("Refaça a busca", state, client=client).kind == "no_results"
    assert intents[-1].brands == ["lenovo"]
    assert send(f"Nao tenho preferencia {link} marca{price}", state, client=client).kind == "updated"
    assert "brand:lenovo" not in state.facts and state.facts["brand:*"].criterion.kind == "waiver"
    assert send("Refaça a busca", state, client=client).kind == "no_results"
    assert not intents[-1].brands
    if price:
        assert intents[-1].price.max_price == 3500


@pytest.mark.parametrize("waiver", [
    "nao tenho nenhum teto de qualquer marca",
    "nao tenho limite fixo de orcamento de qualquer marca",
    "nao tenho preferencia quanto a marca nem orcamento",
])
def test_joint_waivers_clear_completed_brand_and_budget(api_search, waiver):
    client, _, intents = api_search
    state = ChatState("direct")
    assert send("Notebook para estudar", state, client=client).kind == "no_results"
    assert send("Exijo Lenovo ate 3500", state, client=client).kind == "updated"
    assert send("Refaça a busca", state, client=client).kind == "no_results"
    assert intents[-1].price.max_price == 3500 and intents[-1].brands == ["lenovo"]
    assert send(waiver, state, client=client).kind == "updated"
    assert state.facts["ceiling"].criterion.kind == "waiver"
    assert send("Refaça a busca", state, client=client).kind == "no_results"
    assert intents[-1].price.max_price is None and not intents[-1].brands


@pytest.mark.parametrize("opening", [
    "Gostaria de comprar um bom notebook", "Ola, gostaria de comprar um notebook para estudar",
    "Gostaria de ver um notebook", "Gostaria de buscar um notebook", "Gostaria de encontrar um notebook",
    "Gostaria de pesquisar notebooks", "Gostaria de comprar um celular", "Gostaria de comprar uma cafeteira",
    "Gostaria de comprar um monitor", "Prefiro comprar um notebook", "Gostaria de um bom notebook",
    "Gostaria de um novo notebook", "Gostaria de opcoes de notebook", "Fone sem cabo",
    "Monitor sem borda", "Tenis sem cadarco", "Cafeteira sem capsula", "Notebook para estudar sem travar",
    "Notebook que nao trava", "Notebook que nao esquenta",
])
@pytest.mark.parametrize("price", ["ate 3500", "idealmente por menos de 3500 reais"])
def test_description_is_not_a_price_operator(api_search, opening, price):
    client, _, intents = api_search
    message = f"{opening} {price} com Bluetooth"
    assert send(message, ChatState("direct"), client=client).kind == "no_results"
    intent = intents[-1]
    assert intent.price.max_price == 3500
    assert intent.price.is_hard_constraint == price.startswith("ate")
    assert intent.required_features == ["bluetooth"]
    assert not intent.excluded_features and "bluetooth" not in intent.preferred_features


@pytest.mark.parametrize("prefix", [
    "nao quero pagar", "nao aceito gastar", "prefiro nao gastar", "dispenso pagar",
    "nao gostaria de pagar", "nao quero que custe", "prefiro investir", "nao quero um notebook",
    "nao gostaria de comprar um notebook", "nao prefiro um notebook", "dispenso um notebook",
])
@pytest.mark.parametrize("price", [
    "ate 3500", "de preferencia por menos de 3500 reais", "idealmente entre 2000 e 3500", "por R$ 3500",
])
def test_ambiguous_cost_or_product_stops_before_following_feature(api_search, prefix, price):
    client, calls, intents = api_search
    message = f"Notebook para estudar, {prefix} {price} com 16 GB de RAM"
    assert send(message, ChatState("direct"), client=client).kind == "clarification"
    assert not calls and not intents


@pytest.mark.parametrize("clause", [
    "nao quero pagar nada acima de 4000 com tela OLED",
    "nao aceito gastar um valor de R$ 3500 com Bluetooth",
    "nao exijo a marca Dell obrigatoria",
    "nao tenho exigencia de 16 GB de RAM obrigatorios",
    "nao somente a marca Dell",
    "nao so da marca Dell",
    "nao apenas tela OLED",
    "sem Windows até 4000 com 16 GB de RAM",
    "não posso pagar acima de 4000 com Bluetooth",
    "não aceito usado até 4000 com tela OLED",
    "não pretendo gastar muito mais de 4000",
    "que não venha com Bluetooth",
    "que não tenha 16 GB de RAM",
])
@pytest.mark.parametrize("mode", ["api", "direct"])
def test_conflicting_polarity_never_reaches_transport_or_planner(api_search, clause, mode):
    _, calls, intents = api_search
    with httpx.Client(transport=httpx.MockTransport(no_external)) as client:
        result = send(f"Notebook para estudar, {clause}", ChatState(mode), client=client)
    assert result.kind == "clarification"
    assert not calls and not intents


@pytest.mark.parametrize("restriction", [
    "sem Windows", "não aceito usado", "não quero usado", "não quero recondicionado",
    "sem bateria fraca", "sem carregador", "dispenso tela touch", "abro mão de tela touch",
    "exijo certificação militar", "certificação militar obrigatória",
])
@pytest.mark.parametrize("template", [
    "{} com 16 GB de RAM", "{} até 4000 com 16 GB de RAM", "{} até 4000 com Bluetooth",
    "com Bluetooth e {} até 4000 com 16 GB de RAM", "com Bluetooth até 4000 e {}",
])
def test_each_restriction_needs_its_own_target(api_search, restriction, template):
    client, calls, intents = api_search
    message = f"Notebook para estudar, {template.format(restriction)}"
    assert send(message, ChatState("direct"), client=client).kind == "clarification"
    assert not calls and not intents


@pytest.mark.parametrize("negative", [
    "não posso pagar", "não consigo pagar", "não consigo gastar", "não pretendo gastar",
    "não tenho como pagar", "não dá para pagar", "não quero pagar muito", "não posso investir tanto",
    "não conseguiria desembolsar muito", "não posso arcar com", "não posso",
])
@pytest.mark.parametrize("floor", ["acima de 4000", "mais de R$ 4.000", "idealmente acima de 4000 reais"])
@pytest.mark.parametrize("tail", ["", " com 16 GB de RAM"])
def test_negated_cost_cannot_become_a_floor(api_search, negative, floor, tail):
    client, calls, intents = api_search
    message = f"Notebook para estudar, {negative} {floor}{tail}"
    assert send(message, ChatState("direct"), client=client).kind == "clarification"
    assert not calls and not intents


@pytest.mark.parametrize("verb", ["posso pagar", "consigo gastar", "pretendo investir"])
def test_affirmative_cost_keeps_ceiling_and_feature(api_search, verb):
    client, _, intents = api_search
    message = f"Notebook para estudar, {verb} até 3500 com Bluetooth"
    assert send(message, ChatState("direct"), client=client).kind == "no_results"
    assert intents[-1].price.max_price == 3500 and intents[-1].price.min_price is None
    assert intents[-1].required_features == ["bluetooth"]


@pytest.mark.parametrize("description", ["que não trava", "que não esquenta", "que não faz barulho"])
@pytest.mark.parametrize("budget", ["", " até 3500"])
@pytest.mark.parametrize(("target", "field", "expected"), [
    ("com 16 GB de RAM", "required_features", "16GB RAM"),
    ("com Bluetooth", "required_features", "bluetooth"),
    ("com SSD 512GB", "required_features", "512GB SSD"),
    ("com tela OLED", "required_features", "oled"),
    ("de preferência com Bluetooth", "preferred_features", "bluetooth"),
    ("somente Dell", "brands", "dell"),
])
def test_relative_negation_ends_before_target(api_search, description, budget, target, field, expected):
    client, _, intents = api_search
    message = f"Notebook {description}{budget} {target}"
    assert send(message, ChatState("direct"), client=client).kind == "no_results"
    intent = intents[-1]
    assert expected in getattr(intent, field)
    assert expected not in intent.excluded_features + intent.excluded_brands
    if field == "preferred_features":
        assert not intent.required_features
    if budget:
        assert intent.price.max_price == 3500


@pytest.mark.parametrize(("waiver", "remaining_floor"), [
    ("de marca nem de orçamento", None), ("por marca nem por orçamento", None),
    ("de marca nem teto", 1500), ("de marca e nem orçamento", None),
    ("quanto à marca e nem de limite de preço", 1500),
    ("por marca nem por limite de orçamento", 1500),
])
def test_coordinated_waivers_clear_only_the_requested_bounds(api_search, waiver, remaining_floor):
    client, calls, intents = api_search
    state = ChatState("direct")
    assert send("Notebook para estudar", state, client=client).kind == "no_results"
    assert send("Exijo Lenovo", state, client=client).kind == "updated"
    assert send("A partir de 1500", state, client=client).kind == "updated"
    assert send("Até 3500", state, client=client).kind == "updated"
    assert send("Refaça a busca", state, client=client).kind == "no_results"
    before = intents[-1]
    assert before.brands == ["lenovo"] and (before.price.min_price, before.price.max_price) == (1500, 3500)
    calls.clear()
    intents.clear()
    assert send(f"Não tenho preferência {waiver}", state, client=client).kind == "updated"
    assert not calls and not intents
    assert send("Refaça a busca", state, client=client).kind == "no_results"
    assert not intents[-1].brands
    assert (intents[-1].price.min_price, intents[-1].price.max_price) == (remaining_floor, None)


@pytest.mark.parametrize("negative", [
    "não pode ser", "não deve ser", "não posso ir", "não consigo ir", "não gostaria que fosse",
    "não dá", "sem ser", "sem ficar", "nunca deveria ser", "não seria aceitável se fosse",
])
@pytest.mark.parametrize("comparison", [
    "acima de 4000", "mais de R$ 4.000", "abaixo de 4000", "até 4000", "entre 2000 e 4000",
])
@pytest.mark.parametrize("tail", ["", " com 16 GB de RAM"])
def test_negative_comparison_needs_no_cost_verb_to_stop_search(api_search, negative, comparison, tail):
    client, calls, intents = api_search
    message = f"Notebook para estudar, {negative} {comparison}{tail}"
    assert send(message, ChatState("direct"), client=client).kind == "clarification"
    assert not calls and not intents


@pytest.mark.parametrize(("comparison", "low", "high"), [
    ("pode ser acima de 2000", 2000, None), ("deve ser até 3500", None, 3500),
    ("pode ser entre 2000 e 3500", 2000, 3500),
])
@pytest.mark.parametrize("api_search", [UserIntent(query="notebook", category="notebook")], indirect=True)
def test_affirmative_comparison_retains_its_direction(api_search, comparison, low, high):
    client, _, intents = api_search
    message = f"Notebook para estudar, {comparison} com 16 GB de RAM"
    assert send(message, ChatState("direct"), client=client).kind == "no_results"
    intent = intents[-1]
    assert (intent.price.min_price, intent.price.max_price) == (low, high)
    assert intent.price.is_hard_constraint and intent.required_features == ["16GB RAM"]


@pytest.mark.parametrize("predicate", [
    "pode vir com Bluetooth", "deve vir com Bluetooth", "pode ser com tela OLED",
    "conta com Bluetooth", "possui 16 GB de RAM", "pode ter 16 GB de RAM",
    "é com tela OLED", "é somente Dell", "traz 16 GB de RAM", "oferece 16 GB de RAM",
    "inclui 16 GB de RAM", "usa 16 GB de RAM", "aceita 16 GB de RAM", "suporta 16 GB de RAM",
    "exige 16 GB de RAM", "funciona com Bluetooth", "trava e não pode vir com Bluetooth",
    "trava e não deve custar acima de 4000", "trava e não seja somente Dell",
])
@pytest.mark.parametrize("mode", ["api", "direct"])
def test_unclosed_negative_predicate_never_promotes_target(api_search, predicate, mode):
    _, calls, intents = api_search
    with httpx.Client(transport=httpx.MockTransport(no_external)) as client:
        reply = send(f"Notebook que não {predicate}", ChatState(mode), client=client)
    assert reply.kind == "clarification"
    assert not calls and not intents


@pytest.mark.parametrize(("clause", "feature"), [
    ("tem que vir com Bluetooth", "bluetooth"), ("tem que vir com 16 GB de RAM", "16GB RAM"),
    ("tem que ser com tela OLED", "oled"), ("precisa ser com tela OLED", "oled"),
    ("precisa vir com tela OLED", "oled"), ("exijo que tenha 16 GB de RAM", "16GB RAM"),
    ("exijo que venha com Bluetooth", "bluetooth"), ("com Bluetooth indispensável", "bluetooth"),
    ("só quero com 16 GB de RAM", "16GB RAM"),
])
@pytest.mark.parametrize("price", ["", " até 3500"])
def test_full_requirement_marker_is_consumed_by_its_feature(api_search, clause, feature, price):
    client, _, intents = api_search
    assert send(f"Notebook, {clause}{price}", ChatState("direct"), client=client).kind == "no_results"
    intent = intents[-1]
    assert intent.required_features == [feature]
    assert feature not in intent.preferred_features + intent.excluded_features
    if price:
        assert intent.price.max_price == 3500


@pytest.mark.parametrize("link", ["sem marca", "sem a marca", "sem"])
def test_explicit_brand_exclusion_consumes_its_marker(api_search, link):
    client, _, intents = api_search
    assert send(f"Notebook {link} Dell", ChatState("direct"), client=client).kind == "no_results"
    assert intents[-1].excluded_brands == ["dell"]
    assert "dell" not in intents[-1].brands + intents[-1].preferred_features


@pytest.mark.parametrize("predicate", ["trava", "esquenta", "faz barulho", "dá problema", "deixa na mão"])
@pytest.mark.parametrize("connector", ["e custe", "e que custe"])
@pytest.mark.parametrize("feature", ["", " com 16 GB de RAM"])
def test_closed_relative_does_not_negate_affirmative_price(api_search, predicate, connector, feature):
    client, _, intents = api_search
    message = f"Notebook que não {predicate} {connector} até 3500{feature}"
    assert send(message, ChatState("direct"), client=client).kind == "no_results"
    intent = intents[-1]
    assert (intent.price.min_price, intent.price.max_price) == (None, 3500)
    assert intent.required_features == (["16GB RAM"] if feature else [])


def test_resolved_scope_continues_through_required_features(api_search):
    client, _, intents = api_search
    message = "Notebook sem tela OLED com 16GB de RAM e com Bluetooth"
    assert send(message, ChatState("direct"), client=client).kind == "no_results"
    assert intents[-1].excluded_features == ["oled"]
    assert intents[-1].required_features == ["16GB RAM", "bluetooth"]


@pytest.mark.parametrize("clause", [
    "nao quero Dell com tela OLED", "nao prefiro Dell", "prefiro nao ter painel IPS",
])
def test_unresolved_scope_stops_before_http(api_search, clause):
    _, calls, intents = api_search
    with httpx.Client(transport=httpx.MockTransport(no_external)) as client:
        result = send(f"Notebook para estudar, {clause}", ChatState("api"), client=client)
    assert result.kind == "clarification"
    assert not calls and not intents


def test_negated_brand_preference_stops_followup_before_providers(api_search):
    client, calls, intents = api_search
    state = ChatState("direct")
    assert send("Notebook para estudar, prefiro Dell", state, client=client).kind == "no_results"
    assert "dell" in intents[-1].preferred_features
    calls.clear()
    intents.clear()
    assert send("Nao prefiro Dell", state, client=client).kind == "clarification"
    assert not calls and not intents


def test_brand_choice_after_global_waiver_and_ceiling_waiver_with_floor(api_search):
    client, _, intents = api_search
    state = ChatState("direct")
    assert send("Notebook para estudar, a partir de 2000, até 4000", state, client=client).kind == "no_results"
    assert send("Não tenho preferência de marca", state, client=client).kind == "updated"
    assert send("Prefiro Dell", state, client=client).kind == "updated"
    assert "brand:*" not in state.facts
    assert send("Refaça a busca de notebook para estudar, sem teto, a partir de 2000", state, client=client).kind == "no_results"
    assert "dell" in intents[-1].preferred_features and "dell" not in intents[-1].brands
    assert intents[-1].price.min_price == 2000 and intents[-1].price.max_price is None


def test_brand_choice_reuses_category_from_global_waiver_turn(api_search):
    client, _, intents = api_search
    state = ChatState("direct")
    assert send("Notebook para estudar, qualquer marca", state, client=client).kind == "no_results"
    assert send("Prefiro Dell", state, client=client).kind == "updated"
    assert send("Refaça a busca", state, client=client).kind == "no_results"
    assert not intents[-1].brands and "dell" in intents[-1].preferred_features


@pytest.mark.parametrize(("history", "message", "api_search"), [
    (["Notebook 16 GB obrigatórios, somente Lenovo, até 4000"], "Agora quero um monitor 4K até 2000",
     UserIntent(category="monitor", query="4K monitor", price={"max_price": 2000, "currency": "BRL"})),
    (["Notebook, somente Lenovo"], "Não tenho preferência de marca",
     UserIntent(category="notebook", query="laptop")),
    ([], "Notebook a partir de R$ 2000, por volta de R$ 4000",
     UserIntent(category="notebook", query="laptop", price={"min_price": 2000, "max_price": 4000, "currency": "BRL"})),
    ([], "Notebook até 800 euros",
     UserIntent(category="notebook", query="laptop", price={"max_price": 800, "currency": "EUR"})),
    ([], "Mochila para notebook até 300",
     UserIntent(category="mochila", query="laptop backpack", search_query_en="laptop backpack")),
], indirect=["api_search"])
def test_independent_http_chat_keeps_baseline_extractor_output(api_search, history, message, request):
    client, _, intents = api_search
    client.post("/v1/chat", headers={"X-API-Key": API["BUSCAAI_UI_API_KEY"]}, json={
        "message": message, "conversation_history": [{"role": "user", "content": turn} for turn in history],
    })
    assert len(intents) == 1 and intents[0] == request.node.callspec.params["api_search"]


def test_api_reconciles_new_ram_and_checks_use_origin(api_search):
    client, calls, intents = api_search
    state = ChatState("api")
    assert send("Tem notebook Lenovo até 4000?", state, client=client).kind == "no_results"
    before = calls.copy()
    assert send("16 GB obrigatórios", state, client=client).kind == "updated"
    assert calls == before
    assert send("Refaça a busca", state, client=client).kind == "no_results"
    assert intents[-1].required_features == ["16GB RAM"]
    assert not intents[-1].preferred_features
    assert intents[-1].category == "notebook" and intents[-1].price.max_price == 4000


def test_api_checks_use_origin(api_search):
    client, calls, _ = api_search
    state = ChatState("api")
    assert send("Tem notebook Lenovo até 4000?", state, client=client).kind == "no_results"
    assert send("Notebook para estudar", state, client=client).kind == "no_results"
    before = calls.copy()
    env = {**API, "BUSCAAI_CHAT_MAX_HISTORY_MESSAGES": "0"}
    assert send("Busque notebook", state, env=env, client=client).kind == "clarification"
    assert calls == before


def test_api_rejects_unknown_criteria_version_before_extraction(api_search):
    client, calls, _ = api_search
    response = client.post("/v1/chat", headers={"X-API-Key": API["BUSCAAI_UI_API_KEY"]}, json={
        "message": "Busque notebook", "criteria_version": "v2",
    })
    assert response.status_code == 422
    assert not calls


def test_api_cannot_replay_mixed_turn_after_ram_source_is_pruned(api_search):
    client, calls, intents = api_search
    state = ChatState("api")
    assert send("Notebook para estudar até 4000", state, client=client).kind == "no_results"
    assert send("Prefiro Lenovo e pelo menos 16 GB", state, client=client).kind == "updated"
    assert send("Refaça a busca", state, client=client).kind == "no_results"
    assert intents[-1].preferred_features == ["lenovo"] and not intents[-1].brands
    assert intents[-1].required_features == ["16GB RAM"]
    assert send("Não precisa ser Lenovo", state, client=client).kind == "updated"
    before = calls.copy()
    env = {**API, "BUSCAAI_CHAT_MAX_HISTORY_MESSAGES": "2"}
    assert send("Busque notebook para estudar", state, env=env, client=client).kind == "clarification"
    assert calls == before


@pytest.mark.parametrize("mode", ["api", "direct"])
@pytest.mark.parametrize("ram", ["16 GB", "16 GB de RAM"])
@pytest.mark.parametrize("waiver", ["Não precisa ser Lenovo", "Não tenho preferência de marca"])
def test_mixed_brand_and_ram_survive_waiver_and_budget_change(api_search, mode, ram, waiver):
    client, calls, intents = api_search
    state = ChatState(mode)
    assert send("Notebook para estudar até R$ 4.000", state, client=client).kind == "no_results"
    before = calls.copy()
    assert send(f"Prefiro Lenovo e pelo menos {ram}", state, client=client).kind == "updated"
    assert state.facts["brand:lenovo"].criterion.kind == "preference"
    assert state.facts["feature:ram"].criterion.kind == "requirement"
    assert send(waiver, state, client=client).kind == "updated"
    assert calls == before
    for ceiling in (4000, 4500):
        if ceiling == 4500:
            assert send("Posso aumentar o orçamento para R$ 4.500", state, client=client).kind == "updated"
        assert send("Refaça a busca", state, client=client).kind == "no_results"
        intent = intents[-1]
        assert intent.category == "notebook" and intent.price.max_price == ceiling
        assert intent.required_features == ["16GB RAM"]
        assert not intent.preferred_features and not intent.brands and not intent.excluded_brands


@pytest.mark.parametrize(("update", "waiver"), [
    ("Prefiro Lenovo", "Não precisa ser Lenovo"),
    ("Prefiro Lenovo", "Não tenho preferência de marca"),
    ("só novo", "não precisa ser novo"),
    ("16 GB obrigatórios", "não preciso de 16 GB de RAM"),
])
def test_api_waiver_releases_new_obligation_and_excludes_its_source(listed, update, waiver):
    bodies = []

    def remote(req):
        bodies.append(json.loads(req.content))
        return httpx.Response(200, json=listed.model_dump(mode="json"))

    state = ChatState("api")
    with httpx.Client(transport=httpx.MockTransport(remote)) as client:
        assert send("Notebook para estudar até 4000", state, client=client).kind == "results"
        assert send(update, state, client=client).kind == "updated"
        assert send("Refaça a busca", state, client=client).kind == "results"
        assert bodies[-1]["criteria_version"] == "v1"
        assert len(bodies) == 2
        assert send(waiver, state, client=client).kind == "updated"
        assert send("Busque notebook para estudar até 4000", state, client=client).kind == "results"
        assert len(bodies) == 3
        assert update not in [turn["content"] for turn in bodies[-1]["conversation_history"]]


def test_api_waiver_keeps_other_requirement_from_shared_origin(api_search):
    client, calls, intents = api_search
    state = ChatState("api")
    assert send("Notebook para estudar, só novo, 16 GB obrigatórios", state, client=client).kind == "no_results"
    before = calls.copy()
    assert send("Não precisa ser novo", state, client=client).kind == "updated"
    assert calls == before
    assert send("Refaça a busca de notebook para estudar", state, client=client).kind == "no_results"
    assert intents[-1].condition is None
    assert intents[-1].required_features == ["16GB RAM"]


def test_api_home_examples_keep_original_single_turn_queries(listed):
    from buscai.app.ui.components import CATEGORIES

    app = Path(__file__).resolve().parents[1] / "src/buscai/app/app.py"
    quick = next(ast.literal_eval(node.value) for node in ast.parse(app.read_text(encoding="utf-8")).body
                 if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
                 and node.target.id == "QUICK_EXAMPLES")
    queries = {entry[-1] for entry in (*CATEGORIES, *quick)} | {
        "Notebook 16gb acer até R$ 4.000",
        "notebook 16GB RAM até R$ 4.500 para programar",
        "Você tem notebook Lenovo até 4000?",
        "Notebook só Lenovo até 4000",
        "Só para estudar, notebook até 4000",
        "Quero um notebook, apenas até 4000",
        "Quero um notebook, não quero gastar mais de 4000",
        "Notebook menos de 4000",
        "Notebook idealmente até 4000",
    }
    bodies = []

    def remote(req):
        bodies.append(json.loads(req.content))
        return httpx.Response(200, json=listed.model_dump(mode="json"))

    with httpx.Client(transport=httpx.MockTransport(remote)) as client:
        for query in sorted(queries):
            assert send(query, ChatState("api"), client=client).kind == "results", query
            assert bodies[-1]["message"] == query and not bodies[-1]["conversation_history"]
            assert "budget_brl" not in bodies[-1]
            assert "criteria_version" not in bodies[-1]


def test_refused_category_keeps_active_references(listed):
    state = ChatState("api")
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json=listed.model_dump(mode="json")))
    with httpx.Client(transport=transport) as client:
        assert send("Notebook para estudar até 4000", state, client=client).kind == "results"
        old_generation = state.generation
        assert send("Agora quero monitor até 2000, até 2500", state, client=client).kind == "clarification"
        assert state.references_valid and state.generation == old_generation and not state.results_stale
        assert value(state.facts, "category") == "notebook"


@pytest.mark.parametrize("mode", ["api", "direct"])
def test_explicit_veto_keeps_ram_from_mixed_brand_turn(api_search, mode):
    client, calls, intents = api_search
    state = ChatState(mode)
    assert send("Notebook para estudar até 4000", state, client=client).kind == "no_results"
    before = calls.copy()
    assert send("Prefiro Lenovo e pelo menos 16 GB", state, client=client).kind == "updated"
    assert send("Não quero Lenovo", state, client=client).kind == "updated"
    assert calls == before
    assert send("Refaça a busca", state, client=client).kind == "no_results"
    intent = intents[-1]
    assert intent.excluded_brands == ["lenovo"] and not intent.brands
    assert not intent.preferred_features
    assert intent.required_features == ["16GB RAM"] and intent.price.max_price == 4000


def test_preference_waiver_and_user_veto_stay_distinct_at_planner(api_search):
    client, calls, intents = api_search
    state = ChatState("direct")
    assert send("Notebook para estudar, até 4000", state, client=client).kind == "no_results"
    assert send("Prefiro Lenovo", state, client=client).kind == "updated"
    assert send("Refaça a busca", state, client=client).kind == "no_results"
    assert not intents[-1].brands and "lenovo" in intents[-1].preferred_features
    assert send("Não precisa ser Lenovo", state, client=client).kind == "updated"
    assert send("Não procure agora", state, client=client).kind == "updated"
    assert calls["gemini_attempt"] == 2
    assert send("Refaça a busca", state, client=client).kind == "no_results"
    assert not intents[-1].brands and not intents[-1].excluded_brands
    assert "lenovo" not in intents[-1].preferred_features


def test_inclusive_typed_controls_and_zero_history_do_not_drop_hard_origin(api_search):
    client, calls, _ = api_search
    state = ChatState("api")
    assert send("Notebook para estudar, até 4000", state, client=client).kind == "no_results"
    assert send("Apenas ajuste", state, client=client, budget_changed=True).kind == "updated"
    before = calls.copy()
    assert send("Refaça a busca de notebook", state, client=client).kind == "clarification"
    assert calls == before


@pytest.fixture
def listed():
    result = gateway.ask_agent("notebook 16GB RAM até R$ 4.500", environ={"BUSCAAI_UI_MODE": "demo"})
    assert result.kind == "results"
    return result.payload


@pytest.mark.parametrize("env", [API, DIRECT, {"BUSCAAI_UI_MODE": "demo"}])
def test_local_advisor_uses_visible_order_and_clarifies_invalid_refs(env, listed, monkeypatch):
    mode = env["BUSCAAI_UI_MODE"]
    state = ChatState(mode, references_valid=True)
    monkeypatch.setattr(gateway, "_call_http_api", no_external)
    monkeypatch.setattr(gateway._DIRECT_RUNTIME, "get_live_backend", no_external)
    monkeypatch.setattr(gateway, "route_turn_with_function_calling", no_external)
    first, second = listed.search_results.products[:2]
    visible = [second, first]
    answer = send("Compare os dois primeiros", state, env=env, active_products=visible, result_generation=0)
    assert answer.kind == "tool_answer"
    assert answer.text.index(second.canonical_title) < answer.text.index(first.canonical_title)
    for message in ("Compare o #9", "Compare #1 e #9", "Este tem Thunderbolt?", "Compare #1 e #1"):
        assert send(message, state, env=env, active_products=visible, result_generation=0).kind == "clarification"
    assert send("Qual o preço do #1?", state, env=env, active_products=visible, result_generation=0).kind == "tool_answer"
    assert send("Este Acer tem Thunderbolt?", state, env=env, active_products=[first], result_generation=0).kind == "clarification"
    assert send("Compare #1 e #2", state, env=env, active_products=visible, result_generation=99).kind == "clarification"


def test_lightest_answer_requires_evidence_for_each_item():
    def listed_item(title, weight):
        return SimpleNamespace(canonical_title=title, offers=[SimpleNamespace(aspects={"Item Weight": [weight]})])

    state = ChatState("api", references_valid=True)
    visible = [listed_item("A", "1.6 kg"), listed_item("B", "1250 g")]
    result = send("Qual é o mais leve?", state, active_products=visible, result_generation=0)
    assert result.kind == "tool_answer" and "B (1250 g)" in result.text
    result = send("Qual é o mais leve?", state, active_products=visible[:1], result_generation=0)
    assert result.kind == "clarification"


def test_direct_tracing_guards_legacy_router_and_post_search_explainer(monkeypatch, listed):
    monkeypatch.setattr(gateway, "route_turn_with_function_calling", no_external)
    monkeypatch.setattr(gateway, "generate_grounded_ranking_summary", no_external)
    result = gateway.ask_agent(
        "Mostre outro notebook", active_products=listed.search_results.products,
        environ={**DIRECT, "LANGSMITH_TRACING": "true"},
    )
    assert result.kind == "error"

    monkeypatch.setattr(gateway._DIRECT_RUNTIME, "get_or_create", lambda *a, **k: (None, None))

    def during_search(*args, **kwargs):
        monkeypatch.setenv("LANGSMITH_TRACING", "true")
        return gateway.AgentReply("results", payload=listed, mode="direct")

    monkeypatch.setattr(gateway, "_run_orchestrator_turn", during_search)
    assert send("Notebook para estudar", ChatState("direct")).kind == "results"


def test_local_extractors_keep_supported_price_and_drop_retired_category_criteria():
    from buscai.app.service.demo_provider import DemoIntentExtractor

    def model_output(**kwargs):
        return SimpleNamespace(parsed=UserIntent(
            category="notebook", query="notebook", brands=["Lenovo"], required_features=["16 GB RAM"],
            price={"min_price": 2000, "max_price": 4000, "currency": "BRL"},
        ))

    direct = gateway._DirectChatExtractor(
        model="offline", client=SimpleNamespace(models=SimpleNamespace(generate_content=model_output)),
    )
    result = direct.extract("Notebook a partir de R$ 2000, por volta de R$ 4000", conversation_history=[])
    assert (result.price.min_price, result.price.max_price) == (2000, 4000)

    history = [{"role": "user", "content": "Notebook, somente Lenovo, 16 GB obrigatórios, até 4000"}]
    for extractor in (direct, DemoIntentExtractor()):
        result = extractor.extract("Agora quero monitor 4K até 2500", conversation_history=history)
        assert result.category == "monitor"
        assert not result.brands and all("16" not in feat for feat in result.required_features)
        assert result.price.max_price == 2500


@pytest.mark.parametrize("failure", [429, "timeout"])
def test_failure_preserves_confirmed_state_and_never_replays(failure, listed):
    calls = []

    def server(request):
        calls.append(request)
        if len(calls) in {1, 3}:
            return httpx.Response(200, json=listed.model_dump(mode="json"))
        if failure == "timeout":
            raise httpx.ReadTimeout("simulated", request=request)
        return httpx.Response(failure)

    state = ChatState("api")
    with httpx.Client(transport=httpx.MockTransport(server)) as client:
        assert send("Notebook para estudar", state, client=client, turn_id=1).kind == "results"
        confirmed = state.facts
        history = state.history
        completed = state.completed
        assert send("Busque notebook até 4500", state, client=client, turn_id=2).kind == "error"
        assert state.facts == confirmed and state.history == history and state.completed == completed
        assert value(state.pending.facts, "ceiling") == Decimal(4500)
        assert not state.references_valid and state.results_stale
        assert send("Busque notebook até 4500", state, client=client, turn_id=2).kind == "ignored"
        assert len(calls) == 2
        assert send("Refaça a busca", state, client=client).kind == "clarification"
        assert len(calls) == 2
        assert send("Notebook para estudar até 4200", state, client=client).kind == "results"
        assert value(state.facts, "ceiling") == Decimal(4200)
        assert "4500" not in str(json.loads(calls[-1].content)["conversation_history"])


@pytest.mark.parametrize("failure", [422, 429, "timeout"])
@pytest.mark.parametrize("prefix", ["", "Busque "])
def test_remote_failure_drops_rejected_turn_before_simplified_send(prefix, failure, listed):
    payloads = []

    def remote(req):
        body = json.loads(req.content)
        payloads.append(body)
        if len(body["message"]) > 100 or any(len(turn["content"]) > 100 for turn in body["conversation_history"]):
            if failure == "timeout":
                raise httpx.ReadTimeout("simulated", request=req)
            return httpx.Response(failure, json={"detail": [{"loc": ["body", "message"]}]})
        return httpx.Response(200, json=listed.model_dump(mode="json"))

    state = ChatState("api")
    with httpx.Client(transport=httpx.MockTransport(remote)) as client:
        rejected = "Notebook para estudar até 4000 " + "x" * 120
        assert send(rejected, state, client=client).kind == "error"
        assert state.pending.reason == "retry" and not state.history and not state.facts
        assert send(prefix + "notebook até 4000", state, client=client).kind == "results"
        assert len(payloads) == 2 and not payloads[-1]["conversation_history"]
        assert all(turn.text != rejected for turn in state.history)
        assert "use" not in state.facts and state.pending is None


def test_simplified_retry_keeps_confirmed_requirement(listed):
    bodies = []

    def remote(req):
        bodies.append(json.loads(req.content))
        if len(bodies) == 2:
            return httpx.Response(429)
        return httpx.Response(200, json=listed.model_dump(mode="json"))

    state = ChatState("api")
    with httpx.Client(transport=httpx.MockTransport(remote)) as client:
        assert send("Notebook para estudar, 16 GB obrigatórios", state, client=client).kind == "results"
        assert send("Notebook para estudar, OLED obrigatório", state, client=client).kind == "error"
        assert send("Notebook até 4000", state, client=client).kind == "results"
    assert "feature:oled" not in state.facts
    assert state.facts["feature:ram"].criterion.value == "16GB RAM"
    assert "16 GB obrigatórios" in str(bodies[-1]["conversation_history"])
    assert "OLED" not in str(bodies[-1]["conversation_history"])


def test_position_with_brand_confirms_the_number_and_rejects_mismatches(listed):
    products = [
        product.model_copy(update={"canonical_title": title})
        for product, title in zip(listed.search_results.products, ("Lenovo A", "Dell B"), strict=False)
    ]
    state = ChatState("api", references_valid=True)
    for message in ("O #1 Lenovo tem Thunderbolt?", "Compare o #1 da Lenovo e o #2 da Dell"):
        assert send(message, state, active_products=products, result_generation=0).kind == "tool_answer"
    for message in ("O #1 Dell tem Thunderbolt?", "Compare o #1 Dell e o #2 Lenovo"):
        assert send(message, state, active_products=products, result_generation=0).kind == "clarification"
    for query in ("Você tem notebook Lenovo?", "Notebook Lenovo?", "Existe notebook Dell para estudar?"):
        assert gateway.route_turn_deterministic(query, ()).action == "buscar_catalogo"


def test_switch_and_late_reply_cannot_restore_older_results(listed):
    entered, release = Event(), Event()

    def server(request):
        entered.set()
        assert release.wait(timeout=5)
        return httpx.Response(200, json=listed.model_dump(mode="json"))

    state = ChatState("api", references_valid=True)
    with httpx.Client(transport=httpx.MockTransport(server)) as client, ThreadPoolExecutor() as pool:
        earlier = pool.submit(send, "Notebook para estudar", state, client=client, turn_id=1)
        try:
            assert entered.wait(timeout=5)
            reply = send("Agora quero um monitor", state, env={"BUSCAAI_UI_MODE": "demo"}, turn_id=2)
            assert reply.kind == "clarification"
            assert value(state.facts, "category") == "monitor"
            assert state.mode == "demo"
        finally:
            release.set()
        assert earlier.result(timeout=5).kind == "ignored"
    assert state.completed is None
    assert not state.references_valid


@pytest.mark.parametrize("new_scope", [False, True])
def test_same_mode_invalidates_old_numbers_on_category_change_or_empty_result(listed, new_scope):
    calls = []

    def server(request):
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(200, json=listed.model_dump(mode="json"))
        empty = listed.model_copy(update={"status": "no_results", "search_results": None})
        return httpx.Response(200, json=empty.model_dump(mode="json"))

    state = ChatState("api")
    with httpx.Client(transport=httpx.MockTransport(server)) as client:
        first = send("Notebook para estudar até 4000", state, client=client)
        assert first.kind == "results"
        generation = state.generation
        if new_scope:
            output = send("Agora quero um monitor", state, client=client)
            assert output.kind == "clarification" and len(calls) == 1
            assert state.results_stale and state.completed.has_results
            assert value(state.facts, "category") == "monitor"
            assert "ceiling" not in state.facts
        else:
            output = send("Refaça a busca", state, client=client)
            assert output.kind == "no_results" and len(calls) == 2
            assert not state.completed.has_results
        assert state.generation > generation and not state.references_valid
        assert send(
            "Compare #1 e #2", state, client=client, result_generation=generation,
            active_products=listed.search_results.products,
        ).kind == "clarification"


@pytest.mark.parametrize("fails", [False, True])
def test_direct_rag_explicit_budget_once_per_item_and_generation(monkeypatch, fails):
    calls = Counter()

    def provider(request):
        if request.method == "POST":
            calls["oauth_attempt"] += 1
            return httpx.Response(200, json={"access_token": "sample", "expires_in": 7200})
        calls["getItem_attempt"] += 1
        if fails:
            return httpx.Response(500, json={})
        return httpx.Response(200, json={
            "itemId": "sample", "title": "Notebook",
            "price": {"value": "250", "currency": "USD"},
            "localizedAspects": [{"name": "Ports", "value": "Thunderbolt 4"}],
        })

    class Backend(EbayLiveBackend):
        def get_item_details(self, item_id, *, budget):
            calls["getItem_logical"] += 1
            assert budget.remaining_get_item_calls == 1
            return super().get_item_details(item_id, budget=budget)

    item = Candidate(item_id="sample", title="Notebook", source="synthetic", price=Decimal(250), currency="USD")
    enough = item.model_copy(update={"aspects": {"Ports": ("Thunderbolt 4",)}})
    different = item.model_copy(update={"aspects": {"Ports": ("HDMI",)}})
    question = "Tem Thunderbolt?"
    details = ResultDetails()
    budget = RequestCallBudget(max_search_calls=0, max_get_item_calls=1)
    with httpx.Client(transport=httpx.MockTransport(provider)) as ebay_http:
        oauth = EbayOAuthClient(client_id="stub", client_secret="stub", http_client=ebay_http)
        backend = Backend(oauth_client=oauth, http_client=ebay_http, max_retries=1, sleep=lambda _: None)
        monkeypatch.setattr(gateway._DIRECT_RUNTIME, "get_live_backend", lambda *a, **kw: backend)
        assert gateway.ask_product_rag_gateway(question, enough, environ=DIRECT, details=details, call_budget=budget).grounded_in_evidence
        assert not gateway.ask_product_rag_gateway(question, item, environ=DIRECT, details=details).grounded_in_evidence
        assert not gateway.ask_product_rag_gateway(question, different, environ=DIRECT, details=details).grounded_in_evidence
        traced = gateway.ask_product_rag_gateway(
            question, item, environ={**DIRECT, "LANGSMITH_TRACING": "true"}, details=details, call_budget=budget,
        )
        assert "tracing" in traced.answer
        assert not calls

        result = gateway.ask_product_rag_gateway(question, item, environ=DIRECT, details=details, call_budget=budget)
        assert result.grounded_in_evidence is not fails
        assert ("Não foi possível obter" in result.answer) is fails
        assert gateway.ask_product_rag_gateway(question, item, environ=DIRECT, details=details) == result
        assert calls == {"oauth_attempt": 1, "getItem_logical": 1, "getItem_attempt": 2 if fails else 1}
        state = ChatState("direct", references_valid=True)
        result_in_chat = send(
            "Este tem Thunderbolt?", state, active_products=[item], result_generation=0,
            call_budget=RequestCallBudget(max_search_calls=0, max_get_item_calls=1),
        )
        assert result_in_chat.kind == "tool_answer"
        assert item.item_id in state.details.items
        assert calls["getItem_logical"] == 2 and calls["oauth_attempt"] == 1


@pytest.mark.parametrize("change", ["Smartphone até 3000", "Quero um smartphone"])
def test_category_discards_previous_unlabeled_ram(listed, change):
    bodies = []

    def remote(req):
        bodies.append(json.loads(req.content))
        return httpx.Response(200, json=listed.model_dump(mode="json"))

    state = ChatState("api")
    with httpx.Client(transport=httpx.MockTransport(remote)) as client:
        assert send("Notebook até 4000", state, client=client).kind == "results"
        assert send("Pelo menos 16 GB", state, client=client).kind == "updated"
        if send(change, state, client=client).kind == "clarification":
            assert send("Busque agora", state, client=client).kind == "results"
        assert len(bodies) == 2
        assert "16 GB" not in str(bodies[-1])
        assert "16 GB" not in str(state.history)


def test_brand_replay_retires_global_waiver_after_choice():
    from userintent.chat_criteria import apply_explicit_chat_criteria, collect_chat_criteria

    history = [{"role": "user", "content": "Notebook, qualquer marca"}]
    message = "Prefiro Dell. Também considero Framework."
    changes, _ = collect_chat_criteria(message, history)
    assert "brand:*" not in changes
    intent = UserIntent(category="notebook", query="notebook", brands=["Framework", "Lenovo"])
    result = apply_explicit_chat_criteria(intent, message, history)
    assert result.brands == ["Framework"] and "dell" in result.preferred_features


@pytest.mark.parametrize("message", ["Não precisa ser Lenovo", "Não quero Lenovo", "Qualquer marca"])
def test_stale_open_query_cannot_restore_brand(message):
    from userintent.chat_criteria import apply_explicit_chat_criteria

    history = [{"role": "user", "content": "Mochila Lenovo"}]
    intent = UserIntent(category="mochila", query="mochila", brands=["Lenovo"], search_query_en="Lenovo backpack")
    result = apply_explicit_chat_criteria(intent, message, history)
    assert not result.brands
    assert "lenovo" not in (result.search_query_en or "").lower()


@pytest.mark.parametrize("old_brands", [[], ["Lenovo"]])
def test_new_preference_after_global_waiver_does_not_revive_old_brand(old_brands):
    from userintent.chat_criteria import apply_explicit_chat_criteria

    history = [{"role": "user", "content": text} for text in ("Mochila Lenovo", "Qualquer marca")]
    intent = UserIntent(
        category="mochila", query="mochila", brands=old_brands,
        search_query_en="Lenovo backpack", preferred_features=["Lenovo", "impermeável"],
    )
    result = apply_explicit_chat_criteria(intent, "Prefiro Dell", history)
    assert not result.brands
    assert result.search_query_en is None
    assert result.preferred_features == ["impermeável", "dell"]


@pytest.mark.parametrize("mode", ["api", "direct"])
@pytest.mark.parametrize("answer", ["Flexibilize", "Pode ser", "Pode ser sem marca definida",
                                    "Troque só a marca e mantenha os 16 GB"])
def test_consultative_brand_recovery(api_search, mode, answer, monkeypatch):
    # Legacy backend returns a rejection count without per-criterion diagnostics.
    search = gateway._search_reply

    def legacy(*args, **kwargs):
        result = search(*args, **kwargs)
        assert result.kind == "no_results"
        payload = result.payload.model_copy(update={"status": "all_rejected", "assistant_message": "Sem opções."})
        return replace(result, payload=payload, text="Não consegui confirmar as especificações.")

    monkeypatch.setattr(gateway, "_search_reply", legacy)
    client, calls, intents = api_search
    state = ChatState(mode)
    first = send("Notebook 16gb acer até R$ 4.000", state, client=client)
    assert first.kind == "no_results" and "Acer" in first.text and "16 GB" in first.text
    before = calls.copy()
    for question in ("O que está faltando?", "Qual requisito não foi atendido?", "Mostre os mais próximos"):
        assert "Acer" in send(question, state, client=client).text
    assert before == calls
    output = send(answer, state, client=client)
    if output.kind == "updated":
        assert calls == before
        output = send("sim", state, client=client)
    assert output.kind == "no_results"
    assert calls["gemini_attempt"] == before["gemini_attempt"] + 1
    assert not intents[-1].brands and not intents[-1].excluded_brands
    assert intents[-1].price.max_price == 4000
    assert "16GB RAM" in intents[-1].required_features
    assert intents[-1].category == "notebook"


@pytest.mark.parametrize("verb", ["preciso de ", ""])
def test_consultative_lenovo_memory(api_search, verb):
    client, _, intents = api_search
    state = ChatState("api")
    send("Quero comprar um notebook.", state, client=client)
    output = send(f"Vou estudar e programar. Tenho até R$ 4.000. Prefiro Lenovo e {verb}pelo menos 16 GB de RAM.",
                  state, client=client)
    assert output.kind == "no_results"
    assert state.facts["brand:lenovo"].criterion.kind == "preference"
    assert "16GB RAM" in intents[-1].required_features
    assert intents[-1].price.max_price == 4000


def test_consultative_refusal_and_category_change(api_search):
    client, calls, _ = api_search
    state = ChatState("api")
    send("Notebook Acer com 16 GB", state, client=client)
    before = calls.copy()
    assert "manter a marca" in send("Não abro mão da Acer", state, client=client).text
    assert send("Flexibilize", state, client=client).kind == "clarification"
    assert calls == before
    send("Smartphone até R$ 3.000", state, client=client)
    assert "brand:acer" not in state.facts and "feature:ram" not in state.facts
    assert "Acer" not in send("O que está faltando?", state, client=client).text


def test_consultative_ram_and_exclusion_survive_waiver(api_search):
    client, calls, intents = api_search
    state = ChatState("api")
    send("Notebook 16gb acer, não quero Dell", state, client=client)
    before = calls.copy()
    assert send("Não abro mão dos 16 GB", state, client=client).kind == "updated"
    send("Pode ser sem marca definida", state, client=client)
    assert calls == before
    send("Sim", state, client=client)
    assert "16GB RAM" in intents[-1].required_features
    assert [b.lower() for b in intents[-1].excluded_brands] == ["dell"]
    assert not intents[-1].brands


@pytest.mark.parametrize("phrase", ["Pode ser outra marca mantendo os 16 GB", "Libere a marca e mantenha os 16 GB",
                                    "Pode ser sem marca", "Abro mão da marca", "Dispenso a marca",
                                    "Tanto faz a marca", "Pode ser qualquer outra marca"])
def test_brand_waiver_preserves_memory_and_waits_for_confirmation(api_search, phrase):
    client, calls, intents = api_search
    state = ChatState("api")
    send("Notebook 16gb HP até R$ 4.000", state, client=client)
    before = calls.copy()
    send(phrase, state, client=client)
    assert "brand:*" in state.facts and "brand:hp" not in state.facts
    assert calls == before
    send("sim", state, client=client)
    assert not intents[-1].brands and "16GB RAM" in intents[-1].required_features


def test_empty_results_do_not_trigger_search_or_stale_references(api_search):
    client, calls, intents = api_search
    state = ChatState("api")
    first = send("Notebook 16gb HP até R$ 4.000", state, client=client)
    assert "outras marcas" not in first.text
    before = calls.copy()
    for question in ("Mostre alternativas", "Mostre os resultados mais próximos", "Por que foram rejeitados?",
                     "Quais requisitos não foram atendidos?", "Compare #1 e #2", "O #1 tem SSD?",
                     "Tem algum mais barato?", "Qual desses é melhor para programar?", "Qual é o mais leve?"):
        answer = send(question, state, client=client)
        assert "lista atual" not in answer.text and answer.kind == "clarification", question
    send("Não abro mão dos 16 GB", state, client=client)
    send("sim", state, client=client)
    assert before == calls
    send("Posso aumentar o orçamento para R$ 4.500", state, client=client)
    send("sim", state, client=client)
    assert intents[-1].price.max_price == 4500
    send("Quero uma cafeteira", state, client=client)
    assert "lista atual" not in send("O que está faltando?", state, client=client).text


@pytest.mark.parametrize("text,key", [
    ("Notebook 16gb acer para estudar ou trabalhar até R$ 4.000", "brand:acer"),
    ("Cafeteira delonghi até R$ 2.000", "brand:delonghi"), ("Tênis nike corrida até R$ 600", "brand:nike"),
    ("Não abro mão do SSD 512GB", "feature:ssd"), ("Não abro mão do ANC", "feature:anc"),
    ("Não abro mão de tela OLED", "feature:oled"),
])
def test_category_and_requirement_phrasing(text, key):
    from userintent.chat_criteria import read_criteria
    assert any(item.key == key and item.kind == "requirement" for item in read_criteria(text))


@pytest.mark.parametrize("refusal", [
    "Outra marca não", "Não, outra marca não", "Não quero outra marca",
    "Não troque a marca", "Não aceito qualquer marca", "Não pode ser de qualquer marca",
])
def test_brand_refusal_survives_gateway_and_api_replay(api_search, refusal):
    from userintent.chat_criteria import read_criteria

    client, calls, intents = api_search
    original = "Notebook Lenovo com 16 GB de RAM até R$ 4.000"
    assert not any(c.key == "brand:*" for c in read_criteria(refusal))
    state = ChatState("api")
    send(original, state, client=client)
    before = calls.copy()
    assert "manter a marca" in send(refusal, state, client=client).text
    assert state.facts["brand:lenovo"].criterion.kind == "requirement" and "brand:*" not in state.facts
    assert calls == before
    response = client.post("/v1/chat", headers={"X-API-Key": API["BUSCAAI_UI_API_KEY"]}, json={
        "message": refusal, "criteria_version": "v1", "conversation_history": [{"role": "user", "content": original}],
    })
    assert response.status_code == 200
    assert [name.casefold() for name in intents[-1].brands] == ["lenovo"]
    assert intents[-1].price.max_price == 4000 and "16GB RAM" in intents[-1].required_features


def test_conflicting_brand_and_waiver_ask_before_search(api_search):
    from userintent.chat_criteria import collect_chat_criteria

    client, calls, _ = api_search
    state = ChatState("api")
    message = "Notebook Dell, sem preferência de marca"
    assert send(message, state, client=client).kind == "clarification"
    assert not calls and not state.facts
    changes, _ = collect_chat_criteria(message, None)
    assert "ambiguous" in changes and "brand:*" not in changes and "brand:dell" not in changes


@pytest.mark.parametrize("refusal", ["Não", "Outra marca não", "Não abro mão da Acer"])
def test_brand_refusal_keeps_available_price_evidence(refusal):
    state = ChatState("demo")
    env = {"BUSCAAI_UI_MODE": "demo"}
    assert "outras marcas" in send("Notebook Acer com 16 GB até R$ 4000", state, env=env).text
    state.completed = replace(state.completed, nearest_brl=Decimal("4250"))
    before = state.history, state.generation, state.facts.copy()
    for message in (refusal, "Mostre alternativas", "O que dá pra mudar?"):
        reply = send(message, state, env=env)
        assert "4.250,00 com frete" in reply.text and "outras marcas" not in reply.text
        assert (state.history, state.generation, state.facts) == before
