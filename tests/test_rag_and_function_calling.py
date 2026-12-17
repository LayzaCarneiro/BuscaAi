"""Testes das Sprints 4, 5 e 6: Function Calling, RAG Técnico de Produto e Trava Anti-Alucinação."""

from __future__ import annotations

import importlib.util
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

from buscai.advisor import (
    answer_product_question,
    generate_grounded_ranking_summary,
    route_turn_with_function_calling,
)
from buscai.app.service.agent_gateway import ask_agent, ask_product_rag_gateway
from buscai.search.models import Candidate, SellerInfo, ShippingInfo

ROOT = Path(__file__).resolve().parents[1]
APP_FILE = ROOT / "src" / "buscai" / "app" / "app.py"


class _HallucinatingStubGenAI:
    """Cliente LLM simulado que tentaria inventar dados caso a trava pré-LLM não existisse."""

    def __init__(self, fake_text: str, *, function_calls: list[object] | None = None) -> None:
        self.called = False
        self.last_contents: str | None = None

        def _gen(**kwargs: object) -> object:
            self.called = True
            self.last_contents = str(kwargs.get("contents", ""))
            return SimpleNamespace(text=fake_text, function_calls=function_calls)

        self.models = SimpleNamespace(generate_content=_gen)


def test_rag_answers_verified_upgrade_and_battery_specs_accurately() -> None:
    env = {"BUSCAAI_UI_MODE": "demo", "USD_BRL_RATE": "5.50"}
    search_reply = ask_agent("notebook Lenovo 16GB RAM até R$ 4.500 para programar", environ=env)
    assert search_reply.kind == "results"
    assert search_reply.payload is not None and search_reply.payload.search_results is not None
    lenovo_group = search_reply.payload.search_results.products[0]

    # 1. Pergunta sobre upgrade de SSD M.2 -> confirmado na ficha oficial
    qa_ssd = ask_product_rag_gateway("esse notebook permite upgrade de SSD M.2?", lenovo_group, environ=env)
    assert qa_ssd.grounded_in_evidence is True
    assert "upgrade" in qa_ssd.answer.casefold() or "substituível" in qa_ssd.answer.casefold()

    # 2. Pergunta sobre bateria removível -> confirmado na ficha oficial como não removível
    qa_bat = ask_product_rag_gateway("a bateria é removível?", lenovo_group, environ=env)
    assert qa_bat.grounded_in_evidence is True
    assert "não removível" in qa_bat.answer.casefold()


def test_rag_anti_hallucination_blocks_unmentioned_specs_even_with_rogue_llm() -> None:
    """Sprint 6: Garante que o LLM jamais alucina especificações ausentes no anúncio."""
    sparse_candidate = Candidate(
        item_id="ebay-sparse-999",
        source="ebay",
        title="Generic Office Monitor 24 inch FHD",
        price=Decimal("120.00"),
        currency="USD",
        condition="New",
        aspects={"Screen Size": ("24 in",), "Maximum Resolution": ("1920 x 1080",)},
        seller=SellerInfo(username="display_shop", feedback_percentage=Decimal("99.0"), feedback_score=500),
        shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD"),
        details_loaded=True,
    )

    rogue_llm = _HallucinatingStubGenAI("Sim! É bivolt automático 110V/220V e possui porta Thunderbolt 4!")

    # Pergunta sobre voltagem ausente na ficha -> trava pré-LLM bloqueia chamada e informa ausência com honestidade
    res_volt = answer_product_question(
        "qual a voltagem? é 110v ou 220v?",
        sparse_candidate,
        genai_client=rogue_llm,
    )
    assert res_volt.grounded_in_evidence is False
    assert res_volt.used_llm is False
    assert rogue_llm.called is False
    assert "não informou" in res_volt.answer.casefold()
    assert "thunderbolt" not in res_volt.answer.casefold()

    # Pergunta sobre porta Thunderbolt ausente na ficha -> bloqueia invenção
    res_port = answer_product_question(
        "possui porta Thunderbolt ou HDMI 2.1?",
        sparse_candidate,
        genai_client=rogue_llm,
    )
    assert res_port.grounded_in_evidence is False
    assert res_port.used_llm is False
    assert "não informou" in res_port.answer.casefold()


def test_function_calling_agent_clarify_compare_and_product_qa() -> None:
    env = {"BUSCAAI_UI_MODE": "demo", "USD_BRL_RATE": "5.50"}

    # 1. Pedido vago ("quero um presente pro meu pai") -> esclarecimento sem chamar busca cega
    vague = ask_agent("quero um presente pro meu pai", environ=env)
    assert vague.kind == "clarification"
    assert vague.tool_used == "clarify"
    assert vague.text and "R$" in vague.text

    # 2. Busca inicial gera produtos ativos na sessão
    initial = ask_agent(
        "sou estudante de computação, preciso de um notebook até R$ 4.000 para programar",
        environ=env,
    )
    assert initial.kind == "results"
    assert initial.tool_used == "buscar_catalogo"
    assert initial.payload is not None and initial.payload.search_results is not None
    active_groups = list(initial.payload.search_results.products)
    assert len(active_groups) >= 2

    # 3. Conversa aciona ferramenta `comparar_produtos` sobre os itens recomendados
    cmp_reply = ask_agent(
        "compare o #1 com o #2",
        active_products=active_groups,
        environ=env,
    )
    assert cmp_reply.kind == "tool_answer"
    assert cmp_reply.tool_used == "comparar_produtos"
    assert cmp_reply.text is not None
    assert "Comparativo direto" in cmp_reply.text

    # 3b. Pedir para comparar o mesmo produto (#1 com #1) avisa claramente o usuário
    same_cmp = ask_agent(
        "compare o #1 com o #1",
        active_products=active_groups,
        environ=env,
    )
    assert same_cmp.kind == "tool_answer"
    assert same_cmp.text is not None
    assert "mesmo produto" in same_cmp.text.casefold()

    # 4. Conversa aciona ferramenta `consultar_ficha_produto` (RAG) sobre o #1
    qa_reply = ask_agent(
        "esse primeiro permite upgrade de SSD M.2?",
        active_products=active_groups,
        environ=env,
    )
    assert qa_reply.kind == "tool_answer"
    assert qa_reply.tool_used == "consultar_ficha_produto"
    assert qa_reply.text is not None
    assert "upgrade" in qa_reply.text.casefold() or "m.2" in qa_reply.text.casefold()

    # 5. Verifica suporte a `function_calls` nativo do SDK Gemini
    stub_fc_client = _HallucinatingStubGenAI(
        "",
        function_calls=[
            SimpleNamespace(name="comparar_produtos", args={"referencia_a": "Lenovo", "referencia_b": "Dell"})
        ],
    )
    fc_decision = route_turn_with_function_calling(
        "qual dos dois vale mais a pena?",
        active_groups,
        genai_client=stub_fc_client,
    )
    assert fc_decision.action == "comparar_produtos"
    assert fc_decision.used_llm_tool_call is True


def test_llm_explainer_receives_objective_ranking_factors() -> None:
    env = {"BUSCAAI_UI_MODE": "demo", "USD_BRL_RATE": "5.50"}
    res = ask_agent("notebook 16GB RAM até R$ 4.500 para programar", environ=env)
    assert res.payload is not None and res.payload.search_results is not None
    groups = res.payload.search_results.products

    stub_explainer = _HallucinatingStubGenAI(
        "O Lenovo IdeaPad Slim 5 ficou em #1 pelo ótimo equilíbrio entre 16 GB de RAM, frete grátis e vendedor 99.4%."
    )
    summary = generate_grounded_ranking_summary(
        "notebook 16GB RAM até R$ 4.500 para programar",
        groups,
        genai_client=stub_explainer,
    )
    assert summary is not None
    assert "Lenovo IdeaPad Slim 5" in summary
    assert stub_explainer.last_contents is not None
    assert "FATORES OBJETIVOS DE RANQUEAMENTO:" in stub_explainer.last_contents
    assert "Nota:" in stub_explainer.last_contents


@pytest.mark.skipif(
    importlib.util.find_spec("streamlit") is None,
    reason="Extra opcional [ui] (streamlit) não instalado.",
)
def test_streamlit_apptest_results_rag_and_comparison_panel(monkeypatch: pytest.MonkeyPatch) -> None:
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("BUSCAAI_UI_MODE", "demo")

    at = AppTest.from_file(str(APP_FILE), default_timeout=15)
    at.run()
    assert not at.exception

    # Faz busca pela Home
    home_in = [ti for ti in at.text_input if ti.label == "O que você procura?"][0]
    home_in.set_value("notebook Lenovo ou Dell 16GB RAM até R$ 4.500")
    # Remove filtro de marca única enviando pedido geral com múltiplas opções
    home_in.set_value("notebook 16GB RAM até R$ 4.500 para programar")
    [btn for btn in at.button if "Buscar" in btn.label][0].click()
    at.run()
    assert not at.exception
    assert at.session_state["page"] == "resultados"

    # Verifica Split-View unificado: Chat ("Mensagem") + Produtos ("Recomendações Ordenadas") visíveis juntos!
    split_msg_inputs = [ti for ti in at.text_input if ti.label == "Mensagem"]
    assert len(split_msg_inputs) == 1
    initial_rendered = "\n".join(m.value for m in at.markdown)
    assert "Seu Chat Contínuo" in initial_rendered
    assert "Recomendações Ordenadas" in initial_rendered

    # Usa o Tira-Dúvidas Técnico RAG na tela de resultados
    rag_inputs = [ti for ti in at.text_input if ti.label == "Sua dúvida sobre este item"]
    assert len(rag_inputs) == 1
    rag_inputs[0].set_value("permite upgrade de SSD M.2?")
    ask_btns = [btn for btn in at.button if btn.label == "Perguntar"]
    assert len(ask_btns) == 1
    ask_btns[0].click()
    at.run()
    assert not at.exception
    rendered = "\n".join(m.value for m in at.markdown)
    assert "Confirmado na ficha do anúncio" in rendered

    # Usa o Comparador Lado a Lado na tela de resultados
    cmp_btns = [btn for btn in at.button if "Comparar" in btn.label]
    assert len(cmp_btns) == 1
    cmp_btns[0].click()
    at.run()
    assert not at.exception
    rendered_after_cmp = "\n".join(m.value for m in at.markdown)
    assert "Comparação Lado a Lado (SxS)" in rendered_after_cmp
    assert 'class="sxs-table"' in rendered_after_cmp
    assert "sxs-win" in rendered_after_cmp

    # Selecionar o mesmo produto nas duas colunas (opção A == opção B == 0) mostra aviso claro
    native_selectors = {widget.key: widget for widget in at.selectbox}
    if "cmp_b" in native_selectors:
        assert native_selectors["cmp_a"].value == 0
        assert native_selectors["cmp_b"].value == 1
        native_selectors["cmp_b"].set_value(0)
    else:
        assert at.session_state["cmp_a"]["value"] == "0"
        assert at.session_state["cmp_b"]["value"] == "1"
        at.session_state["cmp_b"] = {"value": "0"}
    [btn for btn in at.button if "Comparar" in btn.label][0].click()
    at.run()
    assert not at.exception
    rendered_same = "\n".join(m.value for m in at.markdown)
    assert "Produtos iguais selecionados" in rendered_same
