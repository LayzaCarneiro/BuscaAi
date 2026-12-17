"""Testes do câmbio automático PTAX (cache TTL 24h + fallback) e feedback de etapas em tempo real."""

from __future__ import annotations

import importlib.util
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from buscai.app.service.agent_gateway import ask_agent, ask_product_rag_gateway
from buscai.app.service.demo_provider import build_demo_orchestrator
from buscai.app.ui import components as c
from buscai.config import load_settings
from buscai.pricing import (
    DEFAULT_PTAX_TTL_SECONDS,
    BcbPtaxExchangeRateProvider,
    CurrencyConverter,
    FixedEnvExchangeRateProvider,
    build_exchange_rate_provider,
)

APP_FILE = Path(__file__).resolve().parents[1] / "src" / "buscai" / "app" / "app.py"


def test_ptax_provider_fetches_latest_quote_caches_for_24h_and_refreshes_after_ttl() -> None:
    assert DEFAULT_PTAX_TTL_SECONDS == 86_400.0

    calls = 0
    now = [1_000.0]
    quotes = [
        {
            "value": [
                {"cotacaoCompra": 5.7100, "cotacaoVenda": 5.7120, "dataHoraCotacao": "2026-12-03 13:04:10.123"},
                {"cotacaoCompra": 5.7840, "cotacaoVenda": 5.7856, "dataHoraCotacao": "2026-12-04 13:05:22.456"},
            ]
        },
        {
            "value": [
                {"cotacaoCompra": 5.8200, "cotacaoVenda": 5.8250, "dataHoraCotacao": "2026-12-05 13:02:11.000"},
            ]
        },
    ]

    def _handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        idx = min(calls, len(quotes) - 1)
        calls += 1
        assert dict(request.url.params) == {
            "@dataInicial": "'11-24-2026'", "@dataFinalCotacao": "'12-04-2026'", "$format": "json",
        }
        assert request.url.query == b"%40dataInicial=%2711-24-2026%27&%40dataFinalCotacao=%2712-04-2026%27&%24format=json"
        assert "dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao" in request.url.path
        return httpx.Response(200, json=quotes[idx])

    fallback = FixedEnvExchangeRateProvider(rate="5.50", updated_at="2026-11-29", source="env_fixed_rate")
    client = httpx.Client(transport=httpx.MockTransport(_handler))
    provider = BcbPtaxExchangeRateProvider(
        fallback_provider=fallback,
        ttl_seconds=86_400.0,
        http_client=client,
        clock=lambda: now[0],
        today_fn=lambda: date(2026, 12, 4),
    )
    converter = CurrencyConverter(provider)

    # peek_rate_info nunca aciona rede antes da 1ª busca
    peek_before = converter.peek_rate_info()
    assert calls == 0
    assert peek_before.source == "env_fixed_rate"
    assert peek_before.rate == Decimal("5.50")

    # 1ª consulta busca no BCB e seleciona o boletim mais recente (5.7856)
    first = converter.rate_info()
    assert calls == 1
    assert first.source == "bcb_ptax"
    assert first.rate == Decimal("5.7856")
    assert first.updated_at == "2026-12-04 13:05"
    assert converter.usd_to_brl("100").amount == Decimal("578.56")

    # Dentro da janela de 24h (86.399s depois): usa cache em memória (0 novas chamadas HTTP)
    now[0] += 86_399.0
    cached = converter.rate_info()
    assert calls == 1
    assert cached.rate == Decimal("5.7856")

    # Após 24h completas (86.401s): renova automaticamente no BCB
    now[0] += 2.0
    refreshed = converter.rate_info()
    assert calls == 2
    assert refreshed.rate == Decimal("5.8250")
    assert refreshed.updated_at == "2026-12-05 13:02"
    client.close()


def test_ptax_provider_falls_back_to_env_on_error_with_cooldown_and_stale_while_error() -> None:
    calls = 0
    now = [500.0]
    mode = ["fail"]

    def _handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if mode[0] == "fail":
            raise httpx.ConnectTimeout("BCB indisponível")
        if mode[0] == "empty":
            return httpx.Response(200, json={"value": []})
        return httpx.Response(
            200,
            json={"value": [{"cotacaoVenda": 5.6500, "dataHoraCotacao": "2026-12-04 13:00:00.0"}]},
        )

    fallback = FixedEnvExchangeRateProvider(rate="5.50", updated_at="2026-11-29", source="env_fixed_rate")
    client = httpx.Client(transport=httpx.MockTransport(_handler))
    provider = BcbPtaxExchangeRateProvider(
        fallback_provider=fallback,
        ttl_seconds=86_400.0,
        failure_cooldown_seconds=300.0,
        http_client=client,
        clock=lambda: now[0],
    )

    # Falha inicial -> cai para fallback do .env e ativa cooldown (não repete timeout em cada item!)
    r1 = provider.get_usd_brl_rate()
    r2 = provider.get_usd_brl_rate()
    assert calls == 1
    assert r1.source == "env_fixed_rate"
    assert r1.rate == Decimal("5.50")
    assert r2.rate == Decimal("5.50")

    # Passado o cooldown de 5 min, BCB volta a responder -> assume cotação PTAX
    now[0] += 301.0
    mode[0] = "ok"
    r3 = provider.get_usd_brl_rate()
    assert calls == 2
    assert r3.source == "bcb_ptax"
    assert r3.rate == Decimal("5.6500")

    # 24h depois, se o BCB retornar vazio/falhar, preserva a última PTAX válida em memória (stale-while-error)
    now[0] += 86_401.0
    mode[0] = "empty"
    r4 = provider.get_usd_brl_rate()
    assert calls == 3
    assert r4.source == "bcb_ptax"
    assert r4.rate == Decimal("5.6500")
    client.close()


def test_settings_and_factory_configure_ptax_24h_by_default() -> None:
    default_cfg = load_settings(environ={})
    assert default_cfg.usd_brl_ptax_enabled is True
    assert default_cfg.usd_brl_ptax_ttl_seconds == 86_400

    live_prov = build_exchange_rate_provider(default_cfg, allow_live_ptax=True)
    assert isinstance(live_prov, BcbPtaxExchangeRateProvider)
    live_prov.close()

    disabled_cfg = load_settings(environ={"BUSCAAI_PTAX_ENABLED": "false"})
    fixed_prov = build_exchange_rate_provider(disabled_cfg, allow_live_ptax=True)
    assert isinstance(fixed_prov, FixedEnvExchangeRateProvider)

    with pytest.raises(ValueError):
        load_settings(environ={"BUSCAAI_PTAX_TTL_SECONDS": "10"})


def test_orchestrator_and_gateway_emit_realtime_step_progress_safely() -> None:
    orchestrator, _ = build_demo_orchestrator()
    recorded: list[tuple[str, str]] = []

    res = orchestrator.run(
        "notebook 16GB RAM até R$ 4.500 para programar",
        on_step=lambda code, label: recorded.append((code, label)),
    )
    assert res.ranking_result is not None
    codes = [code for code, _ in recorded]
    assert codes == [
        "prepare_intent_and_plan",
        "search_products",
        "process_semantics",
        "validate_candidates",
        "rank_candidates",
    ]

    # Um erro dentro do callback da UI nunca pode derrubar a busca
    def _broken_callback(_code: str, _label: str) -> None:
        raise RuntimeError("aba fechada pelo usuário")

    res_safe = orchestrator.run("notebook até R$ 4.500", on_step=_broken_callback)
    assert res_safe.ranking_result is not None

    # Modo API emite eventos de progresso ponta a ponta
    demo_reply = ask_agent("notebook 16GB RAM até R$ 4.500", environ={"BUSCAAI_UI_MODE": "demo"})
    assert demo_reply.payload is not None
    payload_json = demo_reply.payload.model_dump(mode="json")

    api_steps: list[str] = []
    mock_api = httpx.Client(transport=httpx.MockTransport(lambda _r: httpx.Response(200, json=payload_json)))
    api_reply = ask_agent(
        "notebook 16GB RAM até R$ 4.500",
        environ={
            "BUSCAAI_UI_MODE": "api",
            "BUSCAAI_API_URL": "http://buscai.local",
            "BUSCAAI_UI_API_KEY": "real_api_key_test_123",
        },
        http_client=mock_api,
        on_step=lambda code, _lbl: api_steps.append(code),
    )
    mock_api.close()
    assert api_reply.kind == "results"
    assert api_steps == ["prepare_intent_and_plan", "search_products", "rank_candidates"]

    # RAG também emite suas 2 etapas em tempo real
    assert demo_reply.payload.search_results is not None
    top_group = demo_reply.payload.search_results.products[0]
    rag_steps: list[str] = []
    qa = ask_product_rag_gateway(
        "qual o armazenamento?",
        top_group,
        environ={"BUSCAAI_UI_MODE": "demo"},
        on_step=lambda code, _lbl: rag_steps.append(code),
    )
    assert qa.answer
    assert rag_steps == ["rag_lookup", "rag_verify"]


def test_ui_components_render_live_progress_and_ptax_summary() -> None:
    prog_html = c.chat_log(
        [{"role": "user", "text": "notebook até R$ 4.500"}],
        typing=True,
        live_progress={
            "active_step": "validate_candidates",
            "completed_steps": ["prepare_intent_and_plan", "search_products", "process_semantics"],
            "active_label": "Filtrando pegadinhas, defeitos e orçamento",
        },
    )
    assert "Busca ao vivo em andamento" in prog_html
    assert "Etapa 4/5" in prog_html
    assert "Filtrando pegadinhas, defeitos e orçamento" in prog_html

    fake_resp = SimpleNamespace(
        profile_id="best_value",
        detected_category="notebook",
        rejected_count=2,
        exchange_rate_info=SimpleNamespace(
            rate=Decimal("5.78"),
            source="bcb_ptax",
            updated_at="2026-12-04 13:05",
        ),
    )
    summary_html = c.search_summary_box(
        fake_resp,
        applied_budget_brl=Decimal("4500"),
        last_user_query="notebook até R$ 4.500",
    )
    assert "PTAX/Banco Central" in summary_html
    assert "2026-12-04 13:05" in summary_html


@pytest.mark.skipif(
    importlib.util.find_spec("streamlit") is None,
    reason="Extra opcional [ui] (streamlit) não instalado.",
)
def test_streamlit_apptest_records_executed_pipeline_steps(monkeypatch: pytest.MonkeyPatch) -> None:
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("BUSCAAI_UI_MODE", "demo")
    at = AppTest.from_file(str(APP_FILE), default_timeout=15)
    at.run()
    assert not at.exception

    home_in = [ti for ti in at.text_input if ti.label == "O que você procura?"][0]
    home_in.set_value("notebook 16GB RAM até R$ 4.500 para programar")
    [btn for btn in at.button if "Buscar" in btn.label][0].click()
    at.run()
    assert not at.exception
    assert at.session_state["last_executed_steps"] == [
        "prepare_intent_and_plan",
        "search_products",
        "process_semantics",
        "validate_candidates",
        "rank_candidates",
    ]
