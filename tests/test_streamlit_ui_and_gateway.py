"""Testes automatizados da interface Streamlit e do gateway de integração (v0.2.0)."""

from __future__ import annotations

import importlib.util
from decimal import Decimal
from pathlib import Path

import httpx
import pytest

from buscai.advisor.agent_tools import ToolRoutingDecision
from buscai.app.service import agent_gateway as gateway
from buscai.app.service.agent_gateway import (
    ask_agent,
    inspect_gateway_status,
    resolve_gateway_mode,
    verify_admin_passcode,
)
from buscai.app.ui import components as c

ROOT = Path(__file__).resolve().parents[1]
APP_FILE = ROOT / "src" / "buscai" / "app" / "app.py"


def test_resolve_gateway_mode_priority_and_fallbacks() -> None:
    mode, label = resolve_gateway_mode(environ={"BUSCAAI_UI_MODE": "demo"})
    assert mode == "demo"
    assert "Demo" in label

    mode_mock, _ = resolve_gateway_mode(environ={"BUSCAAI_USE_MOCK": "1"})
    assert mode_mock == "demo"

    mode_api_auto, _ = resolve_gateway_mode(
        environ={"BUSCAAI_UI_MODE": "auto", "BUSCAAI_API_URL": "http://127.0.0.1:8000"}
    )
    assert mode_api_auto == "api"

    mode_direct_auto, _ = resolve_gateway_mode(
        environ={
            "BUSCAAI_UI_MODE": "auto",
            "GEMINI_API_KEY": "valid_test_gemini_secret_123456",
            "EBAY_CLIENT_ID": "real_ebay_client_id_123",
            "EBAY_CLIENT_SECRET": "real_ebay_client_secret_123",
        }
    )
    assert mode_direct_auto == "direct"

    mode_fallback, _ = resolve_gateway_mode(
        environ={
            "BUSCAAI_UI_MODE": "auto",
            "GEMINI_API_KEY": "valid_test_gemini_secret_123456",
            "EBAY_CLIENT_ID": "coloque_seu_client_id_aqui",
            "EBAY_CLIENT_SECRET": "coloque_seu_client_secret_aqui",
        }
    )
    assert mode_fallback == "demo"


def test_mode_override_admin_passcode_and_cloud_files() -> None:
    import tomllib

    env = {
        "BUSCAAI_UI_MODE": "demo",
        "BUSCAAI_ADMIN_PASSCODE": "banca_buscai_2026",
        "GEMINI_API_KEY": "valid_test_gemini_secret_123456",
        "EBAY_CLIENT_ID": "real_ebay_client_id_123",
        "EBAY_CLIENT_SECRET": "real_ebay_client_secret_123",
    }
    st_default = inspect_gateway_status(environ=env)
    assert st_default.default_mode == "demo"
    assert st_default.effective_mode == "demo"
    assert st_default.live_credentials_ready is True
    assert st_default.passcode_configured is True

    assert verify_admin_passcode("errada", environ=env) is False
    assert verify_admin_passcode("", environ=env) is False
    assert verify_admin_passcode("banca_buscai_2026", environ=env) is True
    assert verify_admin_passcode("coloque_sua_chave_aqui", environ={"BUSCAAI_ADMIN_PASSCODE": "coloque_sua_chave_aqui"}) is False

    st_unlocked = inspect_gateway_status(mode_override="direct", environ=env)
    assert st_unlocked.effective_mode == "direct"

    # Verifica artefatos de deploy no Streamlit Cloud (requirements completo + leve + placeholders seguros)
    ui_reqs = (ROOT / "src" / "buscai" / "app" / "requirements.txt").read_text(encoding="utf-8")
    for required_pkg in (
        "fastapi",
        "fastembed",
        "google-genai",
        "httpx",
        "langgraph",
        "numpy",
        "pydantic",
        "python-dotenv",
        "streamlit",
    ):
        assert required_pkg in ui_reqs, f"Pacote obrigatório ausente em src/buscai/app/requirements.txt: {required_pkg}"
    assert "torch" not in ui_reqs

    secrets_example = tomllib.loads(
        (ROOT / "src" / "buscai" / "app" / "secrets.toml.example").read_text(encoding="utf-8")
    )
    assert secrets_example["BUSCAAI_UI_MODE"] == "demo"


def test_demo_gateway_clarification_results_rejection_and_zero_stdout(capsys: pytest.CaptureFixture[str]) -> None:
    env = {"BUSCAAI_UI_MODE": "demo", "USD_BRL_RATE": "5.50"}

    # 1. Pedido vago -> esclarecimento
    clar = ask_agent("notebook", environ=env)
    assert clar.kind == "clarification"
    assert clar.text and "orçamento" in clar.text.casefold()

    # 2. Continuação multi-turn -> resultados ranqueados com deduplicação e explicabilidade
    history = [
        {"role": "user", "content": "notebook"},
        {"role": "assistant", "content": clar.text},
    ]
    ok = ask_agent(
        "quero 16GB RAM até R$ 4.500 para programar",
        conversation_history=history,
        profile_id="study",
        environ=env,
    )
    assert ok.kind == "results"
    assert ok.payload is not None
    sr = ok.payload.search_results
    assert sr is not None
    assert sr.status == "ok"
    assert sr.detected_category == "notebook"
    assert sr.profile_id == "study"
    assert sr.total_products >= 1
    assert sr.rejected_count >= 1  # candidatos de 8GB ou acima do orçamento descartados

    top_group = sr.products[0]
    assert top_group.explanation.reasons
    assert c.effective_group_price_brl(top_group) is not None

    # Resumo conversacional seguro não vaza URLs nem IDs de anúncios
    summary = ok.payload.conversation_context.assistant_turn_summary
    assert "ebay.com" not in summary.casefold()
    assert "demo-nb-" not in summary.casefold()

    # 3. Restrição rígida impossível -> rejeição preservada com mensagem humana sem jargão técnico
    rejected = ask_agent(
        "notebook 32GB RAM até R$ 1.500",
        budget_brl=Decimal("1500"),
        environ=env,
    )
    assert rejected.kind == "no_results"
    assert rejected.payload is not None
    assert rejected.payload.status == "all_rejected"
    assert rejected.text is not None
    assert "R$ 1.500,00" in rejected.text
    assert "candidato(s)" not in rejected.text.casefold()
    assert "relaxados automaticamente" not in rejected.text.casefold()

    # 3b. Busca aberta econômica e atalho divertido (GTA 6) no Modo Demo retornam opções compatíveis
    affordable = ask_agent("mouse sem fio até R$ 200", environ=env)
    assert affordable.kind == "results"

    gta_quick = ask_agent("jogo GTA 6 PS5 mídia física até R$ 600", environ=env)
    assert gta_quick.kind == "results"
    assert gta_quick.payload is not None and gta_quick.payload.search_results is not None
    assert any("GTA 6" in g.canonical_title for g in gta_quick.payload.search_results.products)

    gta_bare = ask_agent("GTA 6", environ=env)
    assert gta_bare.kind == "results"

    # 4. Compatibilidade retroativa com lista de strings e zero saída em stdout
    legacy = ask_agent(["fone bluetooth com ANC até R$ 2.000"], environ=env)
    assert legacy.kind == "results"

    captured = capsys.readouterr()
    assert captured.out == ""


def test_api_gateway_mode_calls_v1_chat_with_auth_and_handles_errors() -> None:
    env_missing_key = {
        "BUSCAAI_UI_MODE": "api",
        "BUSCAAI_API_URL": "http://buscai.local",
        "BUSCAAI_API_KEYS": "coloque_sua_chave_aqui",
    }
    missing_reply = ask_agent("notebook 16gb", environ=env_missing_key)
    assert missing_reply.kind == "error"
    assert "BUSCAAI_UI_API_KEY" in (missing_reply.text or "")

    demo_reply = ask_agent("monitor 27 pol IPS 144Hz até R$ 2.500", environ={"BUSCAAI_UI_MODE": "demo"})
    assert demo_reply.payload is not None
    sample_json = demo_reply.payload.model_dump(mode="json")

    captured_headers: dict[str, str] = {}

    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.path == "/v1/chat"
        captured_headers.update(dict(req.headers))
        return httpx.Response(200, json=sample_json)

    env_ok = {
        "BUSCAAI_UI_MODE": "api",
        "BUSCAAI_API_URL": "http://buscai.local",
        "BUSCAAI_UI_API_KEY": "valid_ui_b2b_secret_key",
    }
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        api_reply = ask_agent("monitor 27 pol IPS 144Hz até R$ 2.500", environ=env_ok, http_client=client)

    assert api_reply.kind == "results"
    assert api_reply.mode == "api"
    assert captured_headers.get("x-api-key") == "valid_ui_b2b_secret_key"


@pytest.mark.parametrize("mode", ["api", "direct", "demo"])
@pytest.mark.parametrize("length", [499, 500, 501])
def test_gateway_validates_normalized_current_message_before_routing(
    mode: str, length: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    routed = []
    forwarded = []

    def route(message, *_args, **_kwargs):
        routed.append(message)
        return ToolRoutingDecision(action="buscar_catalogo", search_query="Consulta reescrita")

    def execute(request, **_kwargs):
        forwarded.append(request)
        return gateway.AgentReply(kind="no_results")

    monkeypatch.setattr(gateway, "route_turn_deterministic", route)
    monkeypatch.setattr(gateway, "_call_http_api", execute)
    monkeypatch.setattr(gateway, "_run_orchestrator_turn", lambda _, __, request, **kw: execute(request, **kw))
    monkeypatch.setattr(gateway, "build_demo_orchestrator", lambda **_: (None, None))
    monkeypatch.setattr(gateway._DIRECT_RUNTIME, "get_or_create", lambda *_args, **_kw: (None, None))
    env = {
        "BUSCAAI_UI_MODE": mode,
        "GEMINI_API_KEY": "synthetic_gemini_key_123456",
        "EBAY_CLIENT_ID": "synthetic_client_id_123456",
        "EBAY_CLIENT_SECRET": "synthetic_client_secret_123456",
    }
    original = "Notebook " + "x" * (length - len("Notebook "))
    with_whitespace = original.replace(" ", " \t\n ")
    reply = ask_agent(
        f"  {with_whitespace}  ",
        conversation_history=[{"role": " USER ", "content": "  requisito\n\t  anterior  "}],
        budget_brl=Decimal("1500"),
        profile_id="study",
        environ=env,
    )
    if length == 501:
        assert reply.kind == "error"
        assert "500" in (reply.text or "")
        assert not routed
        assert not forwarded
    else:
        assert routed == [original]
        assert len(forwarded) == 1
        assert forwarded[0].message == original
        assert forwarded[0].conversation_history[0].model_dump() == {"role": "user", "content": "requisito anterior"}
        assert forwarded[0].budget_brl == Decimal("1500")
        assert forwarded[0].profile_id == "study"


@pytest.mark.parametrize("mode", ["api", "direct", "demo"])
def test_gateway_history_zero_disables_context_in_all_modes(mode: str, monkeypatch: pytest.MonkeyPatch) -> None:
    def execute(request, **_kwargs):
        assert request.conversation_history == []
        assert request.budget_brl is None
        assert request.profile_id is None
        return gateway.AgentReply(kind="no_results")

    monkeypatch.setattr(gateway, "_call_http_api", execute)
    monkeypatch.setattr(gateway, "_run_orchestrator_turn", lambda _, __, request, **kw: execute(request, **kw))
    monkeypatch.setattr(gateway, "build_demo_orchestrator", lambda **_: (None, None))
    monkeypatch.setattr(gateway._DIRECT_RUNTIME, "get_or_create", lambda *_args, **_kw: (None, None))
    monkeypatch.setattr(
        gateway, "route_turn_with_function_calling", lambda *_args, **_kw: ToolRoutingDecision(action="buscar_catalogo")
    )
    reply = ask_agent(
        "Busque notebook 16 GB",
        conversation_history=[{"role": "user", "content": "Notebook até R$ 1000"}],
        environ={
            "BUSCAAI_UI_MODE": mode,
            "BUSCAAI_CHAT_MAX_HISTORY_MESSAGES": "0",
            "GEMINI_API_KEY": "synthetic_gemini_key_123456",
            "EBAY_CLIENT_ID": "synthetic_client_id_123456",
            "EBAY_CLIENT_SECRET": "synthetic_client_secret_123456",
        },
    )
    assert reply.kind == "no_results"


@pytest.mark.parametrize("user_length", [499, 500, 501])
def test_history_limit_keeps_or_drops_whole_turns(user_length: int) -> None:
    settings = gateway.load_settings(environ={})
    summary = gateway.summarize_chat_turn("ok")
    history = [
        {"role": "assistant", "content": summary},
        {"role": "user", "content": "x" * user_length},
        {"role": "assistant", "content": summary},
        {"role": "user", "content": "Mais RAM"},
        {"role": "assistant", "content": "Resposta de ferramenta com dados comerciais"},
    ]
    packed = gateway._pack_history(history, settings)
    expected = history[1:4] if user_length <= 500 else history[3:4]
    assert [turn.model_dump() for turn in packed] == expected


@pytest.mark.parametrize("max_count, first_chars, expected_count", [(12, 500, 9), (12, 501, 7), (8, 500, 7)])
def test_history_total_and_count_prune_oldest_block(max_count: int, first_chars: int, expected_count: int) -> None:
    settings = gateway.load_settings(environ={"BUSCAAI_CHAT_MAX_HISTORY_MESSAGES": str(max_count)})
    summary = gateway.summarize_chat_turn("ok")
    history = [
        {"role": "user", "content": "x" * (first_chars - len(summary))},
        {"role": "assistant", "content": summary},
        *({"role": "user", "content": str(idx) * 500} for idx in range(7)),
    ]
    packed = gateway._pack_history(history, settings)
    assert len(packed) == expected_count
    assert [turn.model_dump() for turn in packed] == history[-expected_count:]
    assert sum(len(turn.content) for turn in packed) == (4000 if expected_count == 9 else 3500)


def test_gateway_remote_422_omits_unrecognized_field_and_message() -> None:
    def respond(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(422, json={"error": {
            "message": "texto remoto não confiável",
            "details": [{"field": "body.message\nTOKEN=segredo"}],
        }})

    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        reply = ask_agent(
            "Notebook 16 GB",
            environ={"BUSCAAI_UI_MODE": "api", "BUSCAAI_UI_API_KEY": "synthetic_ui_key_123456"},
            http_client=transport,
        )
    assert reply.kind == "error"
    assert reply.text == "A API rejeitou a entrada (HTTP 422). Revise os critérios e os filtros antes de tentar novamente."


def test_ui_components_render_ranked_groups_and_escape_untrusted_html() -> None:
    reply = ask_agent("notebook Lenovo 16GB RAM até R$ 4.500", environ={"BUSCAAI_UI_MODE": "demo"})
    assert reply.payload is not None and reply.payload.search_results is not None
    sr = reply.payload.search_results

    # Injeta título/URL maliciosos em cópia para garantir sanitização contra XSS
    malicious_offer = sr.products[0].offers[0].model_copy(
        update={"item_web_url": "javascript:alert(1)", "brand": "<script>alert(1)</script>"}
    )
    malicious_group = sr.products[0].model_copy(
        update={"canonical_title": "Notebook <b>XSS</b>", "offers": [malicious_offer]}
    )

    panel_html = c.results_panel(
        [malicious_group],
        count=1,
        total_offers=1,
        rejected_count=sr.rejected_count,
        filtered=False,
        warnings=sr.warnings,
    )
    assert "<script>" not in panel_html
    assert "&lt;script&gt;" in panel_html
    assert "javascript:alert" not in panel_html
    assert "Notebook &lt;b&gt;XSS&lt;/b&gt;" in panel_html
    assert "ofertas distintas preservadas" not in panel_html.casefold()
    assert "melhor oferta selecionada:" not in panel_html.casefold()
    assert "% do peso" not in panel_html.casefold()

    summary_html = c.search_summary_box(sr, applied_budget_brl=Decimal("4500"), last_user_query="notebook 16gb")
    assert "Resumo da Busca" in summary_html
    assert "R&#36; 4.500,00" in summary_html


def test_light_theme_config_and_dropdown_css_rules_present() -> None:
    import tomllib
    from buscai.app.ui.styles import GLOBAL_CSS

    cfg = tomllib.loads((ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    assert cfg["theme"]["base"] == "light"
    assert '[data-baseweb="popover"]' in GLOBAL_CSS
    assert 'ul[role="listbox"]' in GLOBAL_CSS
    assert 'li[role="option"]' in GLOBAL_CSS


def test_untested_title_under_used_condition_is_classified_as_parts() -> None:
    from buscai.search.models import Candidate
    from buscai.semantic.representation import extract_product_attributes

    cand = Candidate(
        item_id="ebay-untested-1",
        source="ebay",
        title="Bose Black Wireless Bluetooth ANC Over The Ear Headphones Not Tested NCL",
        price=Decimal("51.83"),
        currency="USD",
        condition="Used",
        categories=("Headphones",),
    )
    attrs = extract_product_attributes(cand)
    assert attrs.condition_bucket == "parts"


@pytest.mark.skipif(
    importlib.util.find_spec("streamlit") is None,
    reason="Extra opcional [ui] (streamlit) não instalado.",
)
def test_streamlit_apptest_navigation_search_and_results(monkeypatch: pytest.MonkeyPatch) -> None:
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("BUSCAAI_UI_MODE", "demo")

    at = AppTest.from_file(str(APP_FILE), default_timeout=15)
    at.query_params["page"] = "busca"
    at.run()
    assert not at.exception

    # Envia pedido completo no formulário de busca
    msg_inputs = [ti for ti in at.text_input if ti.label == "Mensagem"]
    assert len(msg_inputs) == 1
    msg_inputs[0].set_value("notebook 16GB RAM até R$ 4.500 para estudos")

    submit_buttons = [btn for btn in at.button if btn.label == "Enviar"]
    assert len(submit_buttons) == 1
    submit_buttons[0].click()
    at.run()
    assert not at.exception

    # Deve ter redirecionado para a tela de resultados com produtos renderizados
    assert at.session_state["page"] == "resultados"
    rendered_html = "\n".join(m.value for m in at.markdown)
    assert "Recomendações Ordenadas" in rendered_html
    assert "Lenovo IdeaPad Slim 5" in rendered_html
    assert "Detalhes da avaliação" in rendered_html

    # Verifica os seletores HTML Web 1.0 renderizados na tela de resultados
    assert at.session_state["sel_ordenar"]["value"] == "score"
    assert at.session_state["sel_perfil_lateral"]["value"] == "auto"
    assert at.session_state["sel_rag_prod"]["value"] == "0"
    assert at.session_state["cmp_a"]["value"] == "0"
    assert at.session_state["cmp_b"]["value"] == "1"

    # Testa ordenação instantânea por menor preço sem disparar nova chamada externa
    at.session_state["sel_ordenar"] = {"value": "price_asc"}
    at.run()
    assert not at.exception
    assert at.session_state["sort_by"] == "price_asc"

    # Testa filtro de preço funcionando imediatamente no primeiro clique em "Filtrar"
    unfiltered_before = "\n".join(m.value for m in at.markdown)
    assert "Mostrando 1–1 de 1" not in unfiltered_before

    min_inputs = [ti for ti in at.text_input if ti.label == "Mín. (R$)"]
    max_inputs = [ti for ti in at.text_input if ti.label == "Máx. (R$)"]
    filter_btns = [btn for btn in at.button if btn.label == "Filtrar"]
    clear_btns = [btn for btn in at.button if btn.label == "Limpar"]
    assert len(min_inputs) == 1 and len(max_inputs) == 1
    assert len(filter_btns) == 1 and len(clear_btns) == 1

    min_inputs[0].set_value("3750")
    max_inputs[0].set_value("3850")
    filter_btns[0].click()
    at.run()
    assert not at.exception
    assert at.session_state["filters"] == {"min": Decimal("3750"), "max": Decimal("3850")}
    filtered_html = "\n".join(m.value for m in at.markdown)
    assert "Lenovo IdeaPad Slim 5" in filtered_html
    assert "Mostrando 1–1 de 1" in filtered_html
    next(ti for ti in at.text_input if ti.label == "Mensagem").set_value("Compare #1 e #2")
    next(btn for btn in at.button if btn.label == "Enviar").click()
    at.run()
    assert "Quais dois itens da lista atual" in at.session_state["messages"][-1]["text"]

    # Limpar remove o filtro imediatamente no primeiro clique
    clear_btns_now = [btn for btn in at.button if btn.label == "Limpar"]
    clear_btns_now[0].click()
    at.run()
    assert not at.exception
    assert at.session_state["filters"] == {"min": None, "max": None}
    unfiltered_after = "\n".join(m.value for m in at.markdown)
    assert "Mostrando 1–1 de 1" not in unfiltered_after

    for selected, expected in (("study", "study"), ("auto", None)):
        at.session_state["sel_perfil_lateral"] = {"value": selected}
        next(ti for ti in at.text_input if ti.label == "Mensagem").set_value("Apenas ajuste o perfil")
        next(btn for btn in at.button if btn.label == "Enviar").click()
        at.run()
        assert not at.exception
        assert at.session_state["chat_state"].facts["profile"].criterion.value == expected

    next(ti for ti in at.text_input if ti.label == "Mensagem").set_value("Busque notebook 16GB RAM até 100 para estudos")
    next(btn for btn in at.button if btn.label == "Enviar").click()
    at.run()
    assert not at.exception
    assert at.session_state["search_result"] is None
    assert not at.session_state["chat_state"].references_valid

    at.session_state["mode_override"] = "api"
    at.run()
    assert not at.exception
    assert at.session_state["chat_state"].mode == "api"
    assert not at.session_state["chat_state"].history
    assert at.session_state["selected_profile"] == "auto"


def test_retro_html_selector_uses_only_project_palette_and_safe_dom() -> None:
    import re
    from buscai.app.ui.retro_select import (
        RETRO_SELECT_CSS,
        RETRO_SELECT_HTML,
        RETRO_SELECT_JS,
        RETRO_SELECT_PORTAL_CSS,
        _build_option_ids,
    )
    from buscai.app.ui.styles import GLOBAL_CSS

    def _norm_hex_colors(css: str) -> set[str]:
        normalized: set[str] = set()
        for raw in re.findall(r"#[0-9a-fA-F]{3,6}\b", css):
            h = raw.upper()
            if len(h) == 4:
                h = "#" + "".join(ch * 2 for ch in h[1:])
            normalized.add(h)
        return normalized

    project_palette = _norm_hex_colors(GLOBAL_CSS)
    selector_palette = _norm_hex_colors(RETRO_SELECT_CSS + RETRO_SELECT_PORTAL_CSS)
    assert selector_palette, "Componente seletor deve declarar cores da paleta do projeto."
    assert selector_palette <= project_palette, (
        f"Cores fora da paleta do projeto detectadas: {sorted(selector_palette - project_palette)}"
    )

    # Identidade Web 1.0: cantos retos, relevo 3D chanfrado, sombra sólida e acessibilidade ARIA
    assert "border-radius: 0;" in RETRO_SELECT_CSS
    assert "border-radius: 0;" in RETRO_SELECT_PORTAL_CSS
    assert "border-color: #76766B #FFFFFF #FFFFFF #76766B;" in RETRO_SELECT_CSS
    assert "border-color: #FFFFFF #76766B #76766B #FFFFFF;" in RETRO_SELECT_CSS
    assert "box-shadow: 3px 3px 0 #9A988B;" in RETRO_SELECT_PORTAL_CSS
    assert 'role="combobox"' in RETRO_SELECT_HTML
    assert 'aria-haspopup="listbox"' in RETRO_SELECT_HTML

    # Segurança contra XSS: nunca renderiza rótulos de anúncios via innerHTML
    assert "innerHTML" not in RETRO_SELECT_JS
    assert "textContent" in RETRO_SELECT_JS

    # Nenhum st.selectbox padrão restante em app.py
    app_source = APP_FILE.read_text(encoding="utf-8")
    assert ".selectbox(" not in app_source
    assert "retro_selectbox(" in app_source

    # Geração estável de IDs para strings, inteiros e duplicatas
    assert _build_option_ids(["score", "price_asc"]) == ["score", "price_asc"]
    assert _build_option_ids([0, 1, 2]) == ["0", "1", "2"]
    assert _build_option_ids(["a", "a"]) == ["0", "1"]


def test_brand_identity_elements_and_all_home_categories_in_demo_mode() -> None:
    header_html = c.header("Modo Demo", active_page="home", has_results=False)
    home_html = c.home_body()
    how_html = c.how_it_works_page()
    footer_html = c.footer()

    assert "BuscaAI - Guia de Compras Inteligente" in header_html
    assert "Busca inteligente. Escolhas melhores." in header_html
    assert "Guia de Compras Inteligente" in home_html
    assert "Sistema Semântico de Recomendação" in home_html
    assert "Por que usar o BuscaAI?" in home_html
    assert "NOVO!" in home_html
    assert "Trabalho de Extensão" not in footer_html
    assert "Trabalho de Extensão" not in how_html
    assert "Layza, Erley, Gustavo, Jonas e Waldeney - All rights reserved" in footer_html

    expected_categories = {
        "Informática",
        "Eletrônicos",
        "Livros",
        "Casa & Decoração",
        "Esportes",
        "Moda",
        "Games",
    }
    assert {name for _, name, _ in c.CATEGORIES} == expected_categories

    env = {"BUSCAAI_UI_MODE": "demo", "USD_BRL_RATE": "5.50"}
    for _, cat_name, sample_query in c.CATEGORIES:
        reply = ask_agent(sample_query, environ=env)
        assert reply.kind == "results", f"Categoria da Home falhou no modo Demo: {cat_name}"
        assert reply.payload is not None and reply.payload.search_results is not None
        assert reply.payload.search_results.total_products >= 1


@pytest.mark.skipif(
    importlib.util.find_spec("streamlit") is None,
    reason="Extra opcional [ui] (streamlit) não instalado.",
)
def test_streamlit_apptest_home_direct_search_and_how_it_works(monkeypatch: pytest.MonkeyPatch) -> None:
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("BUSCAAI_UI_MODE", "demo")

    # 1. Página Como Funciona renderiza sem exceções
    at_how = AppTest.from_file(str(APP_FILE), default_timeout=15)
    at_how.query_params["page"] = "como_funciona"
    at_how.run()
    assert not at_how.exception
    how_rendered = "\n".join(m.value for m in at_how.markdown)
    assert "Sistema Semântico de Recomendação" in how_rendered
    assert "Layza, Erley, Gustavo, Jonas e Waldeney" in how_rendered

    # 2. Busca direta na própria Home redireciona e entrega recomendações
    at_home = AppTest.from_file(str(APP_FILE), default_timeout=15)
    at_home.run()
    assert not at_home.exception
    home_inputs = [ti for ti in at_home.text_input if ti.label == "O que você procura?"]
    assert len(home_inputs) == 1
    home_inputs[0].set_value("livro Clean Code programação até R$ 350")
    home_btns = [btn for btn in at_home.button if "Buscar" in btn.label]
    assert len(home_btns) == 1
    home_btns[0].click()
    at_home.run()
    assert not at_home.exception
    assert at_home.session_state["page"] == "resultados"
    results_rendered = "\n".join(m.value for m in at_home.markdown)
    assert "Clean Code" in results_rendered


@pytest.mark.skipif(
    importlib.util.find_spec("streamlit") is None,
    reason="Extra opcional [ui] (streamlit) não instalado.",
)
def test_streamlit_quick_suggestions_disabled_while_processing_and_cleared_after_reply(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import streamlit as st
    from streamlit.testing.v1 import AppTest
    from buscai.app.service import agent_gateway

    monkeypatch.setenv("BUSCAAI_UI_MODE", "demo")

    # 1. Na tela de busca vazia, os 4 botões de sugestões rápidas ficam habilitados
    at = AppTest.from_file(str(APP_FILE), default_timeout=15)
    at.query_params["page"] = "busca"
    at.run()
    assert not at.exception

    quick_keys = {f"quick_{i}" for i in range(4)}
    quick_btns_idle = [btn for btn in at.button if btn.key in quick_keys]
    assert len(quick_btns_idle) == 4
    assert all(btn.disabled is False for btn in quick_btns_idle)

    # 2. Enquanto uma mensagem enviada está em processamento, os botões de sugestões rápidas
    #    devem ser atualizados com disabled=True antes de process_pending() bloquear,
    #    impedindo cliques repetidos que interrompem e reiniciam o processamento.
    def _pause_in_flight(*_args: object, **_kwargs: object) -> object:
        st.stop()
        raise AssertionError("unreachable")

    monkeypatch.setattr(agent_gateway, "ask_agent", _pause_in_flight)

    at_busy = AppTest.from_file(str(APP_FILE), default_timeout=15)
    at_busy.query_params["page"] = "busca"
    at_busy.run()
    assert not at_busy.exception

    msg_inputs = [ti for ti in at_busy.text_input if ti.label == "Mensagem"]
    msg_inputs[0].set_value("notebook")
    send_btns = [btn for btn in at_busy.button if btn.label == "Enviar"]
    send_btns[0].click()
    at_busy.run()
    assert not at_busy.exception
    assert at_busy.session_state["awaiting_agent"] is True

    quick_btns_busy = [btn for btn in at_busy.button if btn.key in quick_keys]
    assert len(quick_btns_busy) == 4
    assert all(btn.disabled is True for btn in quick_btns_busy)
    send_btns_busy = [btn for btn in at_busy.button if btn.label == "Enviar"]
    assert len(send_btns_busy) == 1 and send_btns_busy[0].disabled is True

    # 3. Após o agente responder com esclarecimento na tela de busca, os atalhos são removidos
    monkeypatch.undo()
    monkeypatch.setenv("BUSCAAI_UI_MODE", "demo")

    at_clar = AppTest.from_file(str(APP_FILE), default_timeout=15)
    at_clar.query_params["page"] = "busca"
    at_clar.run()
    assert not at_clar.exception

    msg_inputs_clar = [ti for ti in at_clar.text_input if ti.label == "Mensagem"]
    msg_inputs_clar[0].set_value("notebook")
    send_btns_clar = [btn for btn in at_clar.button if btn.label == "Enviar"]
    send_btns_clar[0].click()
    at_clar.run()
    assert not at_clar.exception
    assert at_clar.session_state["page"] == "busca"
    assert at_clar.session_state["awaiting_agent"] is False
    assert len(at_clar.session_state["messages"]) == 2
    assert [btn for btn in at_clar.button if btn.key in quick_keys] == []


def test_non_specialist_proposal_scenarios_specialist_translation_and_decision_guide() -> None:
    from buscai.catalog_registry import load_default_registry
    from buscai.pricing import CurrencyConverter, FixedEnvExchangeRateProvider
    from buscai.search.query_builder import QueryBuilder
    from userintent.schema import PriceConstraint, UserIntent

    registry = load_default_registry()
    converter = CurrencyConverter(FixedEnvExchangeRateProvider(rate=Decimal("5.50"), updated_at="test"))
    builder = QueryBuilder(currency_converter=converter, max_queries=2)

    # 1. Estudante de computação + programar + jogar casualmente -> perfil mais capaz (16GB), não subdimensiona em 8GB
    cs_student_intent = UserIntent(
        category="notebook",
        price=PriceConstraint(max_price=4000, currency="BRL", is_hard_constraint=True),
        use_cases=["estudos", "programação", "jogar casualmente"],
        profile_context=["estudante de computação"],
        query="sou estudante de computação, preciso de um notebook para programar e jogar casualmente",
    )
    resolved_prof = registry.resolve_profile_for_intent(cs_student_intent)
    assert resolved_prof is not None
    assert resolved_prof.profile_id == "best_performance"

    plan_3d = builder.build(
        UserIntent(
            category="notebook",
            use_cases=["modelagem 3D"],
            query="notebook para modelagem 3D",
        )
    )
    assert plan_3d.primary_query is not None
    assert plan_3d.primary_query.query_text == "laptop"
    assert len(plan_3d.queries) == 2
    assert "RTX" in plan_3d.queries[1].query.query_text
    assert "16GB RAM" in plan_3d.queries[1].query.query_text

    # 2. Cenário exato da Proposta ponta a ponta + explicação conectada + trade-off honesto + guia rápido
    env = {"BUSCAAI_UI_MODE": "demo", "USD_BRL_RATE": "5.50"}
    proposal_query = "sou estudante de computação, preciso de um notebook até R$ 4.000 para programar e jogar casualmente"
    reply = ask_agent(proposal_query, environ=env)
    assert reply.kind == "results"
    assert reply.payload is not None and reply.payload.search_results is not None
    sr = reply.payload.search_results
    assert sr.total_products >= 2

    panel_html = c.results_panel(
        list(sr.products),
        count=len(sr.products),
        total_offers=sr.total_offers,
        all_groups=list(sr.products),
        user_query=proposal_query,
        applied_budget_brl=Decimal("4000"),
    )
    assert "Para decidir sem dúvida:" in panel_html
    assert "Boa escolha para programar e jogar:" in panel_html
    assert "Transparência:" in panel_html

    # 3. Cenário de modelagem 3D sem citar placa de vídeo recomenda opção com RTX no topo
    modeling_query = "quero um notebook para modelagem 3D até R$ 5.500"
    reply_3d = ask_agent(modeling_query, environ=env)
    assert reply_3d.kind == "results"
    assert reply_3d.payload is not None and reply_3d.payload.search_results is not None
    assert any("RTX" in g.canonical_title for g in reply_3d.payload.search_results.products)


def test_cloud_ram_guard_stub_backend_and_embedding_fallback(tmp_path: Path) -> None:
    import logging

    from buscai.app.service.agent_gateway import (
        _FallbackEmbeddingProvider,
        _build_safe_embedding_service,
        _is_memory_constrained_container,
    )
    from buscai.config import load_settings
    from buscai.semantic.embeddings import (
        DeterministicStubEmbeddingProvider,
        EmbeddingModelLoadError,
        EmbeddingService,
        FastEmbedEmbeddingProvider,
    )

    # 1. Backend "stub" explícito aceito em Settings e EmbeddingService.from_settings
    stub_settings = load_settings(environ={"BUSCAAI_EMBEDDING_BACKEND": "stub"})
    assert stub_settings.embedding_backend == "stub"
    stub_svc = EmbeddingService.from_settings(stub_settings)
    assert stub_svc.model_info().backend == "stub"

    # 2. Detecção automática de cgroup <= 1.5 GB (ex.: Streamlit Community Cloud 1 GB = 1073741824)
    cgroup_1gb = tmp_path / "memory.max"
    cgroup_1gb.write_text("1073741824\n", encoding="utf-8")
    assert _is_memory_constrained_container(environ={}, cgroup_paths=(cgroup_1gb,)) is True
    assert (
        _is_memory_constrained_container(
            environ={"BUSCAAI_FORCE_HEAVY_EMBEDDINGS": "true"},
            cgroup_paths=(cgroup_1gb,),
        )
        is False
    )

    cgroup_max = tmp_path / "memory_unbounded.max"
    cgroup_max.write_text("max\n", encoding="utf-8")
    assert _is_memory_constrained_container(environ={}, cgroup_paths=(cgroup_max,)) is False

    # Container de nuvem restrito usa automaticamente projeção leve (evita OOM-Kill do modelo ONNX de ~470 MB)
    cloud_svc = _build_safe_embedding_service(
        load_settings(environ={"BUSCAAI_EMBEDDING_BACKEND": "fastembed"}),
        logging.getLogger("test.cloud"),
        environ={"STREAMLIT_SHARING_MODE": "streamlit"},
    )
    assert cloud_svc.model_info().backend == "stub"

    # 3. _FallbackEmbeddingProvider degrada sem quebrar a busca se o modelo pesado falhar ao carregar
    broken_primary = FastEmbedEmbeddingProvider(
        model_loader=lambda _name: (_ for _ in ()).throw(RuntimeError("falha simulada ONNX"))
    )
    resilient = _FallbackEmbeddingProvider(
        broken_primary,
        DeterministicStubEmbeddingProvider(),
        logger=logging.getLogger("test.fallback"),
    )
    vecs = resilient.embed_queries(["notebook 16GB RAM para programar"])
    assert vecs.shape == (1, 384)
    assert resilient.info().backend == "stub"
    with pytest.raises(EmbeddingModelLoadError):
        broken_primary.embed_queries(["teste"])

