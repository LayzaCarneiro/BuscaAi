"""Testes unitários e de integração para Busca Aberta (Open Category Search)."""

from __future__ import annotations

from decimal import Decimal

from buscai.app.service.agent_gateway import ask_agent
from buscai.pricing import CurrencyConverter, FixedEnvExchangeRateProvider
from buscai.search import QueryBuilder
from buscai.search.models import Candidate, ShippingInfo
from buscai.search.query_builder import sanitize_open_search_query_en, translate_open_category_en
from buscai.validation import EvidenceValidator
from userintent.schema import PriceConstraint, UserIntent


def _converter() -> CurrencyConverter:
    return CurrencyConverter(FixedEnvExchangeRateProvider(rate="5.50", updated_at="2026-11-30", source="env_fixed_rate"))


def test_sanitize_open_search_query_en_strips_prices_and_subjective_words() -> None:
    cleaned = sanitize_open_search_query_en("best cheap DeLonghi espresso coffee machine under $300 USD")
    assert cleaned == "DeLonghi espresso coffee machine"
    assert sanitize_open_search_query_en("   ") is None
    assert sanitize_open_search_query_en(None) is None


def test_query_builder_supports_mapped_and_arbitrary_open_categories() -> None:
    builder = QueryBuilder(currency_converter=_converter(), max_queries=2)

    # 1. Categoria aberta mapeada deterministicamente (mesmo sem search_query_en)
    mapped_intent = UserIntent(
        category="cafeteira expresso",
        required_features=["inox"],
        price=PriceConstraint(max_price=1650, currency="BRL", is_hard_constraint=True),
        query="cafeteira expresso inox",
    )
    mapped_plan = builder.build(mapped_intent)
    assert mapped_plan.is_supported_mvp_category is False
    assert mapped_plan.canonical_category == "cafeteira expresso"
    assert mapped_plan.primary_query is not None
    assert "espresso machine" in mapped_plan.primary_query.query_text
    assert "stainless steel" in mapped_plan.primary_query.query_text
    assert mapped_plan.primary_query.max_price_usd == Decimal("300.00")

    # 2. Categoria aberta totalmente livre via search_query_en gerada pelo Gemini
    free_intent = UserIntent(
        category="barraca de camping",
        brands=["Coleman"],
        price=PriceConstraint(max_price=1100, currency="BRL", is_hard_constraint=True),
        query="barraca de camping 4 pessoas impermeável",
        search_query_en="4 person waterproof camping tent under $200",
    )
    free_plan = builder.build(free_intent)
    assert free_plan.is_supported_mvp_category is False
    assert free_plan.primary_query is not None
    q_txt = free_plan.primary_query.query_text
    assert "Coleman" in q_txt
    assert "camping tent" in q_txt
    assert "200" not in q_txt  # cláusula monetária sanitizada


def test_open_category_validator_approves_main_product_and_rejects_accessories() -> None:
    validator = EvidenceValidator(currency_converter=_converter())

    intent = UserIntent(
        category="tablet",
        brands=["Samsung"],
        price=PriceConstraint(max_price=2200, currency="BRL", is_hard_constraint=True),
        query="tablet Samsung para estudos",
        search_query_en="Samsung tablet",
    )

    real_tablet = Candidate(
        item_id="tab-ok",
        source="ebay",
        title="Samsung Galaxy Tab A9+ 11 inch 128GB Wi-Fi Tablet Graphite",
        price=Decimal("219.00"),
        currency="USD",
        brand="Samsung",
        condition="NEW",
        categories=("Tablets & eBook Readers",),
        shipping=ShippingInfo(cost=Decimal("0.00"), currency="USD", free_shipping=True),
        details_loaded=True,
    )
    res_ok = validator.validate_candidate(real_tablet, intent)
    assert res_ok.eligible is True
    assert res_ok.strictly_verified is True
    by_id = {e.criterion_id: e for e in res_ok.evaluations}
    assert by_id["hard:category"].status == "satisfied"

    # Capinha barata disfarçada na busca por tablet deve ser rejeitada
    cheap_case = Candidate(
        item_id="tab-case",
        source="ebay",
        title="Samsung Galaxy Tab A9+ Shockproof Silicone Case Cover Black",
        price=Decimal("9.99"),
        currency="USD",
        brand="Samsung",
        condition="NEW",
        categories=("Cases, Covers & Skins",),
        shipping=ShippingInfo(cost=Decimal("0.00"), currency="USD", free_shipping=True),
        details_loaded=True,
    )
    res_case = validator.validate_candidate(cheap_case, intent)
    assert res_case.eligible is False
    by_id_case = {e.criterion_id: e for e in res_case.evaluations}
    assert by_id_case["hard:category"].status == "not_satisfied"

    # Se o próprio usuário pediu explicitamente uma capa, ela passa normalmente
    case_intent = UserIntent(
        category="capa para tablet",
        brands=["Samsung"],
        query="capa protetora para tablet Samsung",
        search_query_en="Samsung tablet protective case",
    )
    res_wanted_case = validator.validate_candidate(cheap_case, case_intent)
    assert res_wanted_case.eligible is True


def test_demo_gateway_supports_open_categories_end_to_end() -> None:
    assert translate_open_category_en("cafeteira expresso") == "espresso machine"
    reply = ask_agent(
        "cafeteira expresso inox até R$ 1.800",
        environ={"BUSCAAI_UI_MODE": "demo", "USD_BRL_RATE": "5.50"},
    )
    assert reply.kind == "results"
    assert reply.payload is not None
    sr = reply.payload.search_results
    assert sr is not None
    assert sr.detected_category == "cafeteira expresso"
    assert sr.total_products >= 1
