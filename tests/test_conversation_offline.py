"""Text-only Streamlit session through the actual gateway, API, graph and simulated catalog."""

from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest
from test_api_chat_multiturn import _API_KEY, _build_multiturn_app

from buscai.app.service import agent_gateway
from buscai.app.service.chat_state import value


@pytest.mark.parametrize("recovery", [False, True])
def test_conversation_through_streamlit_and_api(monkeypatch, recovery):
    app, extractor, backend = _build_multiturn_app()
    for key, val in {
        "BUSCAAI_UI_MODE": "api", "BUSCAAI_API_URL": "http://testserver", "BUSCAAI_UI_API_KEY": _API_KEY,
    }.items():
        monkeypatch.setenv(key, val)
    original = agent_gateway.ask_agent

    with TestClient(app) as client:
        def through_api(*args, **kwargs):
            return original(*args, **kwargs, http_client=client)

        monkeypatch.setattr(agent_gateway, "ask_agent", through_api)
        ui = AppTest.from_file(str(Path(agent_gateway.__file__).parents[1] / "app.py"), default_timeout=15)
        ui.query_params["page"] = "busca"
        ui.run()

        def send(text):
            next(t for t in ui.text_input if t.label == "Mensagem").set_value(text)
            next(b for b in ui.button if b.label == "Enviar").click()
            ui.run()
            assert not ui.exception
            return ui.session_state["messages"][-1]["text"]

        if recovery:
            # The simulated extractor knows Lenovo. Make that brand unavailable in the catalog.
            original_search = backend.search

            def without_lenovo(*args, **kwargs):
                result = original_search(*args, **kwargs)
                return result.model_copy(update={"candidates": tuple(
                    item for item in result.candidates if item.brand != "Lenovo"
                )})

            monkeypatch.setattr(backend, "search", without_lenovo)
            first = send("Notebook 16gb Lenovo até R$ 4.000")
            assert "outras marcas" in first and "apenas a marca" in first, first
            before = backend.calls
            assert "Marca" in send("O que está faltando?")
            assert "outras marcas" in send("Mostre os mais próximos")
            assert backend.calls == before
            assert "marca" in send("Se eu trocar de marca, ajuda?")
            assert backend.calls == before
            response = send("Flexibilize")
            assert len(extractor.history_snapshots) == 2
            assert "ficha técnica" in response, response
            summary = ui.session_state["last_user_query"].lower()
            assert "notebook" in summary and "16 gb" in summary and "4.000" in summary
            assert "lenovo" not in summary and "flexibilize" not in summary
            result = ui.session_state["search_result"].search_results
            assert result.products and all("16GB" in p.canonical_title for p in result.products)
            assert all(p.offers[0].brand != "Lenovo" for p in result.products)
            return
        send("Quero comprar um notebook.")
        assert not backend.calls and not extractor.history_snapshots
        send("Vou usar para estudar e programar. Tenho até R$ 4.000.")
        assert ui.session_state["page"] == "resultados"
        assert ui.session_state["chat_state"].mode == "api"
        count = backend.calls
        send("Prefiro Lenovo e pelo menos 16 GB de RAM.")
        assert backend.calls == count
        send("Refaça a busca")
        assert backend.calls > count
        send("Não precisa ser Lenovo.")
        send("Posso aumentar o orçamento para R$ 4.500.")
        send("Refaça a busca")
        state = ui.session_state["chat_state"]
        assert value(state.facts, "ceiling") == Decimal("4500")
        assert state.facts["brand:lenovo"].criterion.kind == "waiver"
        result = ui.session_state["search_result"]
        assert result.conversation_context.applied_budget_brl == Decimal("4500")
        products = result.search_results.products
        assert len(products) >= 2
        assert all("16GB" in p.canonical_title for p in products)
        assert len({p.offers[0].brand for p in products}) > 1
        before = backend.calls, len(extractor.history_snapshots), state.generation
        assert "R$" in send("Tem algum mais barato?")
        assert "16 GB" in send("Qual desses é melhor para programação?")
        answer = send("Compare os dois primeiros.")
        assert answer.index(products[0].canonical_title) < answer.index(products[1].canonical_title)
        assert before == (backend.calls, len(extractor.history_snapshots), state.generation)


@pytest.mark.parametrize("question", ["Tem algum mais barato?", "Qual desses é melhor para programação?"])
def test_no_search_for_stale_references(question):
    from buscai.app.service.chat_state import ChatState

    state = ChatState("demo", generation=2, references_valid=True)
    reply = agent_gateway.ask_agent(
        question, state=state, result_generation=1, active_products=[object(), object()],
        environ={"BUSCAAI_UI_MODE": "demo"},
    )
    assert reply.kind == "clarification"
    assert state.completed is None


@pytest.mark.parametrize("answer", ["Não tenho preferência.", "Pode pesquisar agora", "Sem preferência de marca"])
def test_optional_details_do_not_block_open_category(answer):
    from buscai.app.service.chat_state import ChatState

    app, extractor, backend = _build_multiturn_app()
    env = {"BUSCAAI_UI_MODE": "api", "BUSCAAI_API_URL": "http://testserver", "BUSCAAI_UI_API_KEY": _API_KEY}
    with TestClient(app) as client:
        session = ChatState("api")
        other = ChatState("api")
        first = agent_gateway.ask_agent("Quero uma cafeteira", state=session, environ=env, http_client=client)
        assert first.kind == "clarification"
        assert not backend.calls and not extractor.history_snapshots
        agent_gateway.ask_agent(answer, state=session, environ=env, http_client=client)
        assert len(extractor.history_snapshots) == 1
        assert backend.calls > 0
        assert value(session.facts, "category") == "cafeteira"
        assert not other.facts and not other.history and other.completed is None


def test_programming_answer_uses_only_unambiguous_ram_evidence():
    from types import SimpleNamespace

    def product(*values):
        return SimpleNamespace(offers=[SimpleNamespace(aspects={"RAM Size": values})])

    question = "Qual deles é melhor para programar?"
    env = {"BUSCAAI_UI_MODE": "direct"}
    for groups, recommend in [
        ([product("8 GB"), product("16 GB")], True),
        ([product("8 GB"), product("16 GB", "4 GB")], False),
        ([product("16 GB"), product("16 GB")], False),
        ([product(), product("16 GB")], False),
    ]:
        reply = agent_gateway.ask_agent(question, active_products=groups, environ=env)
        assert reply.kind == "tool_answer"
        assert ("priorizaria a opção #2" in reply.text) == recommend


def test_older_api_cannot_silently_drop_explicit_criteria():
    import httpx

    from buscai.app.service.chat_state import ChatState

    calls = []

    def legacy(request):
        calls.append(request)
        return httpx.Response(422, json={"error": {"details": [{"field": "body.criteria_version"}]}})

    env = {"BUSCAAI_UI_MODE": "api", "BUSCAAI_API_URL": "http://testserver", "BUSCAAI_UI_API_KEY": _API_KEY}
    with httpx.Client(transport=httpx.MockTransport(legacy)) as client:
        state = ChatState("api")
        agent_gateway.ask_agent("Quero um notebook", state=state, environ=env, http_client=client)
        result = agent_gateway.ask_agent("16 GB obrigatórios", state=state, environ=env, http_client=client)
    assert result.kind == "error" and "versão do servidor" in result.text
    assert len(calls) == 1
    assert state.completed is None


def test_programming_with_absent_aspects():
    from types import SimpleNamespace

    group = SimpleNamespace(offers=[SimpleNamespace(aspects=None)])
    reply = agent_gateway.ask_agent("Qual desses é melhor para programação?", active_products=[group, group],
                                    environ={"BUSCAAI_UI_MODE": "demo"})
    assert reply.kind == "tool_answer" and "evidência suficiente" in reply.text


@pytest.mark.parametrize("title,aspects,source", [
    ("Notebook 16 GB RAM", {}, "title"),
    ("Notebook", {"RAM Size": ("16 GB",)}, "aspects.RAM Size"),
    ("Notebook 16 GB RAM", {"RAM Size": ("8 GB",)}, None),
    ("Notebook", {"RAM Size": ("16 GB", "8 GB")}, None),
    ("Notebook 16GB/32GB RAM", {}, None),
    ("Notebook 16 GB SSD", {}, None),
    ("Notebook 8/16GB DDR5", {}, None),
    ("Notebook 8GB/16GB LPDDR5", {}, None),
    ("Notebook 16GB RAM", {}, None),
])
def test_consultative_ram_evidence(title, aspects, source):
    from buscai.search.models import Candidate
    from buscai.validation.validator import EvidenceValidator
    from userintent import UserIntent

    item = Candidate(item_id="synthetic", source="fixture", title=title, price=100, currency="USD",
                     categories=("notebook",), aspects=aspects,
                     short_description="8GB LPDDR5 memory" if title == "Notebook 16GB RAM" and not aspects else None)
    intent = UserIntent(category="notebook", query="notebook", required_features=["16GB RAM"])
    validation = EvidenceValidator().validate_candidate(item, intent)
    ram = next(ev for ev in validation.evaluations if ev.criterion_id.startswith("hard_feature:"))
    assert ram.status == ("satisfied" if source else "unknown")
    assert ram.source_field == source


def test_rejection_details_do_not_add_overlapping_failures_or_unknowns():
    from types import SimpleNamespace

    from buscai.api.chat import _rejection_details
    from buscai.search.models import Candidate
    from buscai.validation.models import ValidationPipelineResult
    from buscai.validation.validator import EvidenceValidator
    from userintent import UserIntent

    intent = UserIntent(category="notebook", query="notebook", brands=["Acer"], required_features=["16GB RAM"])
    validator = EvidenceValidator()
    items = tuple(validator.validate_candidate(
        Candidate(item_id=str(i), source="fixture", title="Dell Notebook " + spec, brand="Dell",
                  price=100, currency="USD", categories=("notebook",)), intent)
        for i, spec in enumerate(["16GB RAM", "8GB RAM", "512GB SSD"]))
    report = _rejection_details(SimpleNamespace(validation_result=ValidationPipelineResult(rejected_candidates=items)))
    assert "Marca fora do pedido em 3 anúncios" in report
    assert "Em 1 anúncio, apenas a marca" in report
    assert "RAM sem confirmação em 1 anúncio" in report
    assert "RAM fora do pedido em 1 anúncio" in report


@pytest.mark.parametrize("request_text", [
    "Notebook 16gb Lenovo até R$ 1.000",
    "Vou estudar e programar. Tenho até R$ 1.000. Prefiro Lenovo e preciso de pelo menos 16 GB de RAM.",
])
def test_price_blocker_does_not_prompt_brand_waiver(request_text):
    from buscai.app.service.chat_state import ChatState

    app, extractor, backend = _build_multiturn_app()
    env = {"BUSCAAI_UI_MODE": "api", "BUSCAAI_API_URL": "http://testserver", "BUSCAAI_UI_API_KEY": _API_KEY}
    state = ChatState("api")
    with TestClient(app) as client:
        if request_text.startswith("Vou"):
            agent_gateway.ask_agent("Quero comprar um notebook.", state=state, environ=env, http_client=client)
        first = agent_gateway.ask_agent(request_text, state=state, environ=env, http_client=client)
        assert "Orçamento" in first.text and "outras marcas" not in first.text
        before = backend.calls, len(extractor.history_snapshots)
        agent_gateway.ask_agent("Pode ser", state=state, environ=env, http_client=client)
        assert before == (backend.calls, len(extractor.history_snapshots))


@pytest.mark.parametrize("criterion,label", [
    ("hard_feature:144hz", "144 Hz"), ("hard:model:odyssey g5", "Modelo"),
    ("hard:excluded_brand:dell", "Marca excluída"), ("excluded_feature:oled", "Característica excluída"),
])
def test_rejection_labels_for_display_model_and_exclusions(criterion, label):
    from types import SimpleNamespace

    from buscai.api.chat import _rejection_details

    ev = SimpleNamespace(criterion_id=criterion, priority="hard", status="not_satisfied")
    item = SimpleNamespace(evaluations=[ev], hard_unknown_count=0, hard_not_satisfied_count=1)
    report = _rejection_details(SimpleNamespace(validation_result=SimpleNamespace(all_validations=[item])))
    assert label in report and "apenas" in report


def test_hypothetical_budget_and_explicit_increase():
    from buscai.app.service.chat_state import ChatState

    app, extractor, backend = _build_multiturn_app()
    env = {"BUSCAAI_UI_MODE": "api", "BUSCAAI_API_URL": "http://testserver", "BUSCAAI_UI_API_KEY": _API_KEY}
    state = ChatState("api")
    with TestClient(app) as client:
        def ask(text):
            return agent_gateway.ask_agent(text, state=state, environ=env, http_client=client)
        assert ask("Notebook Lenovo com 16 GB até R$ 1.000").kind == "no_results"
        before = backend.calls, len(extractor.history_snapshots), state.history, state.facts.copy()
        for message in ("E se eu abrir mão só da marca, já ajuda?", "E se puder ser qualquer marca?",
                        "Se eu trocar a marca, resolve?", "Mostre alternativas", "O que dá pra mudar?"):
            answer = ask(message)
            assert "R$ 2.860,00" in answer.text and "limite" in answer.text, answer.text
            assert before == (backend.calls, len(extractor.history_snapshots), state.history, state.facts)
        ask("E se eu aumentar para R$ 4.000?")
        assert value(state.facts, "ceiling") == 1000
        ask("Posso aumentar para R$ 4.000")
        assert ask("Sim").kind == "results"
        from buscai.app.service.chat_state import search_summary
        summary = search_summary(state.facts, "Sim")
        assert "Notebook" in summary and "4.000" in summary and "16 GB" in summary and "Lenovo" in summary


@pytest.mark.parametrize("question", ["Qual desses vale mais a pena pra quem vai programar todo dia?",
                                      "Entre esses, qual você recomenda para programação?",
                                      "Qual deles é melhor pra programar?"])
def test_programming_recommendation_uses_visible_ram_evidence(question):
    from types import SimpleNamespace
    from buscai.app.service.chat_state import ChatState

    def group(ram):
        ev = SimpleNamespace(criterion_id="hard_feature:16gb ram", status="satisfied",
                             source_field="title", evidence=f"{ram} GB RAM")
        offer = SimpleNamespace(aspects={}, validation=SimpleNamespace(criteria=[ev]))
        return SimpleNamespace(offers=[offer])

    state = ChatState("demo", references_valid=True)
    reply = agent_gateway.ask_agent(question, active_products=[group(16), group(32)], state=state,
                                    result_generation=0, environ={"BUSCAAI_UI_MODE": "demo"})
    assert reply.kind == "tool_answer" and "#2" in reply.text and "32 GB" in reply.text
    assert not state.facts


def test_pending_and_rejected_search_keep_criteria_on_hypotheses():
    from buscai.app.service.chat_state import ChatState

    state = ChatState("demo")

    def ask(message):
        return agent_gateway.ask_agent(message, state=state, environ={"BUSCAAI_UI_MODE": "demo"})

    ask("Quero comprar um notebook")
    previous = state.history
    assert ask("E se eu puder gastar até R$ 350?").kind == "clarification"
    assert state.history == previous and "ceiling" not in state.facts
    first = ask("Notebook Acer com 16 GB de RAM até R$ 350 para faculdade")
    assert first.kind == "no_results"
    assert "Todos os anúncios" in ask("E se eu abrir mão só da marca, já ajuda?").text
    previous = state.history, state.generation
    scenario = ask("E com R$ 3.000, já dá?")
    assert "até R$ 3.000,00" in scenario.text and "mudando só o teto" in scenario.text
    assert "não consegui confirmar" in scenario.text and state.completed.diagnosis not in scenario.text
    assert ask("Sim").kind == "clarification"
    assert previous == (state.history, state.generation)
    assert value(state.facts, "ceiling") == 350 and "brand:acer" in state.facts


def test_demo_chat_preserves_requirements_through_confirmation_and_reset(monkeypatch):
    monkeypatch.setenv("BUSCAAI_UI_MODE", "demo")
    ui = AppTest.from_file(str(Path(agent_gateway.__file__).parents[1] / "app.py"), default_timeout=15)
    ui.query_params["page"] = "busca"
    ui.run()

    def send(message):
        next(t for t in ui.text_input if t.label == "Mensagem").set_value(message)
        next(b for b in ui.button if b.label == "Enviar").click()
        ui.run()
        assert not ui.exception
        return ui.session_state["messages"][-1]["text"]

    assert "outras marcas" in send("Notebook 16gb acer")
    state = ui.session_state["chat_state"]
    generation = state.generation
    assert "ainda não definiu um teto" in send("E se eu aumentar o limite?")
    assert "outras marcas" in send("Sim")
    assert "brand:acer" in state.facts and state.generation == generation
    assert "Posso pesquisar" in send("Pode ser sem marca definida")
    send("Sim")
    assert state.generation == generation + 1
    summary = ui.session_state["last_user_query"].lower()
    assert "notebook" in summary and "16 gb" in summary and "acer" not in summary
    assert "programação" in send("Qual desses vale mais a pena pra quem vai programar todo dia?")
    assert "Comparativo" in send("Compare os dois primeiros")
    assert state.generation == generation + 1
    ui.button(key="nova_busca").click().run()
    assert not ui.exception
    assert not ui.session_state["chat_state"].facts
    assert not ui.session_state["messages"] and ui.session_state["last_user_query"] is None


def test_tie_on_ram_prefers_lower_cost():
    from types import SimpleNamespace

    def group(cost):
        return SimpleNamespace(offers=[SimpleNamespace(aspects={"RAM": ["16 GB"]})],
                               score_breakdown=SimpleNamespace(total_cost_brl=cost))

    answer = agent_gateway.ask_agent("Qual deles vale mais a pena pra programar?", active_products=[group(3100), group(2900)],
                                     environ={"BUSCAAI_UI_MODE": "demo"})
    assert "#2" in answer.text and "2.900,00" in answer.text


@pytest.mark.parametrize("question", [
    "E se subir para R$ 4.000?",
    "E se meu teto fosse R$ 4.000?",
    "E com R$ 3.000, já dá?",
    "Com R$ 2.000 eu consigo?",
    "E sem a Lenovo, fica mais fácil?",
    "Se eu deixasse a marca em aberto, mudaria algo?",
    "Quais alternativas você sugere?",
])
def test_scenarios_leave_original_order_unchanged(question):
    from buscai.app.service.chat_state import ChatState

    app, extractor, backend = _build_multiturn_app()
    env = {"BUSCAAI_UI_MODE": "api", "BUSCAAI_API_URL": "http://testserver", "BUSCAAI_UI_API_KEY": _API_KEY}
    state = ChatState("api")
    with TestClient(app) as client:
        def ask(text):
            return agent_gateway.ask_agent(text, state=state, environ=env, http_client=client)

        assert ask("Notebook Lenovo com 16 GB até R$ 1.000").kind == "no_results"
        before = backend.calls, len(extractor.history_snapshots), state.history, state.facts.copy()
        answer = ask(question)
        assert answer.kind == "clarification"
        assert "R$ 2.860,00" in answer.text
        assert before == (backend.calls, len(extractor.history_snapshots), state.history, state.facts)
        if "R$" in question:
            assert "frete" in answer.text
            assert ("acima" if "2.000" in question else "caberia") in answer.text
        assert ask("Sim").kind == "clarification"
        assert before == (backend.calls, len(extractor.history_snapshots), state.history, state.facts)


@pytest.mark.parametrize("interruption", [
    "E se eu aumentar o limite?", "E com R$ 5.000, já dá?", "Compare #1 e #2",
])
def test_yes_cannot_accept_an_obsolete_brand_offer(interruption):
    from buscai.app.service.chat_state import ChatState

    state = ChatState("demo")

    def ask(message):
        return agent_gateway.ask_agent(message, state=state, environ={"BUSCAAI_UI_MODE": "demo"})

    assert "outras marcas" in ask("Notebook Acer 16GB até R$ 4000").text
    previous = state.history, state.facts.copy(), state.generation
    assert ask(interruption).kind == "clarification"
    assert ask("Sim").kind == "clarification"
    assert previous == (state.history, state.facts, state.generation)
    assert "outras marcas" in ask("Mostre alternativas").text
    assert ask("Sim").kind == "results"
    assert value(state.facts, "feature:ram") == "16GB RAM"
    assert "brand:acer" not in state.facts


def test_decline_a_search_then_accept_new_prompt():
    from buscai.app.service.chat_state import ChatState

    app, extractor, backend = _build_multiturn_app()
    env = {"BUSCAAI_UI_MODE": "api", "BUSCAAI_API_URL": "http://testserver", "BUSCAAI_UI_API_KEY": _API_KEY}
    state = ChatState("api")
    with TestClient(app) as client:
        def ask(message):
            return agent_gateway.ask_agent(message, state=state, environ=env, http_client=client)

        first = ask("Notebook Lenovo com 16 GB até R$ 1.000")
        assert "Mudar só a marca não basta" not in first.text
        before = backend.calls, len(extractor.history_snapshots)
        assert ask("Até R$ 4.000").kind == "updated"
        assert "Não fiz outra busca" in ask("Não").text
        assert value(state.facts, "ceiling") == 4000
        assert "Posso pesquisar agora" in ask("E se trocar a marca?").text
        assert before == (backend.calls, len(extractor.history_snapshots))
        assert ask("Sim").kind == "results"
        assert "brand:lenovo" in state.facts
        assert len(extractor.history_snapshots) == before[1] + 1


def test_explicit_request_without_a_brand_offer():
    from buscai.app.service.chat_state import ChatState

    state = ChatState("demo")

    def ask(message):
        return agent_gateway.ask_agent(message, state=state, environ={"BUSCAAI_UI_MODE": "demo"})

    assert ask("Se puder buscar notebook Dell com 16 GB até R$ 350").kind == "no_results"
    assert not state.completed.offer_other_brands
    assert ask("Outras marcas").kind == "updated"
    assert "brand:*" in state.facts and "brand:dell" not in state.facts
    assert value(state.facts, "ceiling") == 350
    assert value(state.facts, "feature:ram") == "16GB RAM"
    assert ask("Sim").kind == "no_results"


def test_exclusive_cap_and_known_shipping():
    from types import SimpleNamespace

    from buscai.api.chat import rejection_advice
    from buscai.app.service.chat_state import CompletedSearch
    from buscai.validation.models import BudgetEvaluation

    budget = BudgetEvaluation(status="not_satisfied", priority="hard", budget_currency="BRL",
                              max_price=3000, max_inclusive=False, shipping_known=True,
                              total_price_in_budget_currency=3000)
    blocker = SimpleNamespace(criterion_id="budget", priority="hard", status="not_satisfied")
    item = SimpleNamespace(evaluations=[blocker], hard_unknown_count=0, hard_not_satisfied_count=1,
                           budget_evaluation=budget)
    advice = rejection_advice(SimpleNamespace(validation_result=SimpleNamespace(all_validations=[item])))
    assert advice.over_limit == 1 and advice.nearest_brl == 3000
    last = CompletedSearch(1, {}, False, None, nearest_brl=advice.nearest_brl)
    assert "com frete" in agent_gateway._budget_scenario(last, "e se for ate R$ 3.000")
    assert "caberia" not in agent_gateway._budget_scenario(last, "e se for abaixo de R$ 3.000")


@pytest.mark.parametrize("question", ["Tem algum mais barato?", "Qual deles vale mais a pena pra programar?"])
def test_mixed_shipping_cannot_break_a_tie(question):
    from types import SimpleNamespace

    def group(cost, shipping):
        offer = SimpleNamespace(aspects={"RAM": ["16 GB"]})
        score = SimpleNamespace(total_cost_brl=cost, shipping_known=shipping)
        return SimpleNamespace(offers=[offer], score_breakdown=score)

    answer = agent_gateway.ask_agent(question, active_products=[group(2900, False), group(3100, True)],
                                     environ={"BUSCAAI_UI_MODE": "demo"})
    assert "só alguns preços incluem frete" in answer.text.lower()
    assert "menor preço" not in answer.text and "Menor valor" not in answer.text
