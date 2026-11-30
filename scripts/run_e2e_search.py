"""Execução ponta a ponta do pipeline BuscaAI no terminal.

Fluxo real (modo padrão):
    texto PT-BR -> Gemini (UserIntent) -> QueryBuilder -> eBay Browse API
    -> embeddings/deduplicação -> validação por evidências (+ getItem, relaxamento)
    -> reranking multicritério -> explicações em PT-BR

Uso:
    python scripts/run_e2e_search.py "notebook para programar até 4500 reais"
    python scripts/run_e2e_search.py "fone bluetooth com ANC" --profile best_value --top 3
    python scripts/run_e2e_search.py --demo          # offline, sem chaves (dados sintéticos)

Requisitos do modo real:
    - .env com GEMINI_API_KEY, EBAY_CLIENT_ID e EBAY_CLIENT_SECRET
    - embeddings reais: pip install -e ".[semantic]"  (ou use --embeddings stub)

Conformidade eBay: os anúncios são exibidos apenas no terminal, para o usuário.
O script não grava anúncios em arquivo, banco ou cache. Não redirecione a saída
para arquivos que fiquem armazenados.
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
from collections.abc import Callable, Mapping, Sequence
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from buscai.config import Settings, load_settings
from buscai.observability import configure_logging
from buscai.orchestration import (
    ExecutionStatus,
    OrchestrationDependencies,
    OrchestrationResult,
    SearchOrchestrator,
)
from buscai.pricing import CurrencyConverter, FixedEnvExchangeRateProvider
from buscai.ranking.pipeline import RankingPipeline
from buscai.search.models import Candidate, SearchQuery, SearchResponse, SellerInfo, ShippingInfo
from buscai.search.query_builder import QueryBuilder
from buscai.search.quota import QuotaGuard, RequestCallBudget
from buscai.semantic.embeddings import DeterministicStubEmbeddingProvider, EmbeddingService
from buscai.semantic.pipeline import SemanticSearchProcessor
from buscai.validation.pipeline import ValidationPipeline
from userintent.schema import PriceConstraint, UserIntent

PROFILES = ("best_value", "best_performance", "lowest_price", "professional_use", "study", "everyday_use")

STATUS_MESSAGES = {
    ExecutionStatus.INVALID_PLAN: "Não foi possível montar uma consulta válida para esse pedido.",
    ExecutionStatus.NO_RESULTS: "A busca no eBay não retornou candidatos.",
    ExecutionStatus.ALL_REJECTED: "Todos os candidatos foram rejeitados na validação dos critérios obrigatórios.",
}


class ConfigurationError(RuntimeError):
    """Configuração local insuficiente para o modo escolhido."""


# --------------------------------------------------------------------------- montagem


def build_live_dependencies(
    settings: Settings,
    *,
    embeddings: str,
    logger,
) -> tuple[OrchestrationDependencies, list[Callable[[], None]]]:
    """Monta as dependências reais (Gemini + eBay + embeddings configurados)."""
    from buscai.search import EbayLiveBackend, EbayOAuthClient
    from userintent.llm import IntentExtractor

    missing = []
    if not settings.is_gemini_configured:
        missing.append("GEMINI_API_KEY")
    if not settings.is_ebay_configured:
        missing.append("EBAY_CLIENT_ID / EBAY_CLIENT_SECRET")
    if missing:
        raise ConfigurationError("Variáveis ausentes no .env: " + ", ".join(missing))

    provider = None
    if embeddings == "stub":
        provider = DeterministicStubEmbeddingProvider()
    else:
        module = "fastembed" if settings.embedding_backend == "fastembed" else "sentence_transformers"
        if importlib.util.find_spec(module) is None:
            extra = "semantic-onnx" if module == "fastembed" else "semantic"
            raise ConfigurationError(
                f"Pacote '{module}' não instalado. Rode: pip install -e \".[{extra}]\" "
                "ou use --embeddings stub (similaridade sem significado real)."
            )

    converter = CurrencyConverter(FixedEnvExchangeRateProvider.from_settings(settings))
    quota_guard = QuotaGuard(daily_limit=settings.ebay_daily_quota_limit, logger=logger)
    oauth = EbayOAuthClient.from_settings(settings, logger=logger)
    backend = EbayLiveBackend(
        oauth_client=oauth,
        quota_guard=quota_guard,
        default_marketplace_id=settings.ebay_marketplace_id,
        logger=logger,
    )
    query_builder = QueryBuilder.from_settings(settings)

    deps = OrchestrationDependencies(
        extractor=IntentExtractor.from_settings(settings, logger=logger),
        query_builder=query_builder,
        search_backend=backend,
        semantic_processor=SemanticSearchProcessor.from_settings(settings, provider=provider, logger=logger),
        validation_pipeline=ValidationPipeline(
            currency_converter=converter,
            search_backend=backend,  # permite enriquecimento via getItem
            query_builder=query_builder,  # permite nova busca no relaxamento
            logger=logger,
        ),
        ranking_pipeline=RankingPipeline(converter=converter),
        quota_guard=quota_guard,
        logger=logger,
    )
    return deps, [backend.close, oauth.close]


class _DemoExtractor:
    """Simula o Gemini: pede esclarecimento para pedidos vagos, senão devolve intenção fixa."""

    def extract(self, user_text: str, *, conversation_history=None, request_id=None) -> UserIntent:
        if conversation_history is None and len(user_text.split()) < 3:
            return UserIntent(
                category=None,
                clarification_needed=True,
                clarification_question="Qual produto você procura e qual é o seu orçamento?",
                query=user_text,
            )
        return UserIntent(
            category="notebook",
            price=PriceConstraint(max_price=4500.0, currency="BRL", is_hard_constraint=True),
            required_features=["16GB RAM"],
            use_cases=["estudos"],
            query="notebook para estudos até 4500 reais com 16GB de RAM",
        )


class _DemoBackend:
    """Simula o eBay com anúncios sintéticos fixos."""

    def search(self, query: SearchQuery, *, budget: RequestCallBudget | None = None, request_id=None) -> SearchResponse:
        if budget is not None:
            budget.search_calls_used += 1
        candidates = _demo_candidates()
        return SearchResponse(
            candidates=candidates[: query.limit],
            total_estimated=len(candidates),
            limit=query.limit,
            offset=0,
            calls_used=1,
        )

    def get_item_details(self, item_id: str, **kwargs) -> Candidate | None:
        return None


def _demo_candidates() -> tuple[Candidate, ...]:
    def nb(item_id, title, price, ram, seller_pct, free_ship=True, condition="New"):
        return Candidate(
            item_id=item_id,
            source="demo",
            title=title,
            price=Decimal(price),
            currency="USD",
            condition=condition,
            categories=("notebook",),
            aspects={"RAM Size": (ram,), "SSD Capacity": ("512 GB",)},
            item_web_url=f"https://example.com/demo/{item_id}",
            seller=SellerInfo(username=f"seller-{item_id}", feedback_percentage=seller_pct, feedback_score=1500),
            shipping=ShippingInfo(free_shipping=free_ship, estimated_max_days=5),
        )

    return (
        nb("demo-1", "Lenovo IdeaPad Slim 5 14 Ryzen 7 16GB RAM 512GB SSD", "699.00", "16 GB", 99.2),
        nb("demo-2", "Lenovo IdeaPad Slim 5 14in Ryzen 7 16GB 512GB SSD Laptop", "715.00", "16 GB", 98.1),
        nb("demo-3", "Dell Inspiron 15 Core i5 16GB RAM 512GB SSD", "620.00", "16 GB", 97.5, free_ship=False),
        nb("demo-4", "Acer Aspire 5 Core i5 8GB RAM 512GB SSD", "480.00", "8 GB", 99.0),
        nb("demo-5", "ASUS Zenbook 14 OLED Core Ultra 7 16GB 1TB", "1150.00", "16 GB", 99.6),
    )


def build_demo_dependencies() -> OrchestrationDependencies:
    converter = CurrencyConverter(FixedEnvExchangeRateProvider(rate=Decimal("5.50"), source="demo_fixed_rate"))
    query_builder = QueryBuilder(currency_converter=converter)
    return OrchestrationDependencies(
        extractor=_DemoExtractor(),
        query_builder=query_builder,
        search_backend=_DemoBackend(),
        semantic_processor=SemanticSearchProcessor(EmbeddingService(DeterministicStubEmbeddingProvider())),
        validation_pipeline=ValidationPipeline(currency_converter=converter),
        ranking_pipeline=RankingPipeline(converter=converter),
        quota_guard=QuotaGuard(),
    )


# --------------------------------------------------------------------------- execução


def run_with_clarification(
    orchestrator: SearchOrchestrator,
    text: str,
    *,
    budget_brl: Decimal | None,
    profile_id: str | None,
    limit: int,
    interactive: bool,
    ask: Callable[[str], str] = input,
    max_turns: int = 4,
) -> OrchestrationResult:
    """Executa a busca e, se o Gemini pedir esclarecimento, pergunta ao usuário e repete."""
    history: list[Mapping[str, str]] = []
    current = text
    for _ in range(max_turns):
        result = orchestrator.run(
            current,
            budget_brl=budget_brl,
            profile_id=profile_id,
            limit=limit,
            conversation_history=history or None,
        )
        if result.status is not ExecutionStatus.CLARIFICATION_NEEDED or not interactive:
            return result
        question = result.clarification_question or "Pode dar mais detalhes sobre o produto?"
        try:
            answer = ask(f"\n🤖 {question}\n> ").strip()
        except EOFError:
            answer = ""
        if not answer:
            return result
        history.extend(({"role": "user", "content": current}, {"role": "assistant", "content": question}))
        current = answer
    return result


def _fmt_price(offer) -> str:
    bd = offer.score_breakdown
    cand = offer.candidate
    original = f"{cand.price} {cand.currency}"
    if bd.total_cost_brl is None:
        return original
    label = "total c/ frete" if bd.shipping_known else "frete não informado"
    return f"≈ R$ {bd.total_cost_brl:,.2f} ({label}; original {original}, câmbio estimado)"


def print_result(result: OrchestrationResult, *, top: int, show_offers: bool, out=sys.stdout) -> None:
    p = lambda *a: print(*a, file=out)  # noqa: E731

    if result.intent is not None:
        it = result.intent
        p("\n🧠 Intenção extraída (Gemini)")
        p(f"   categoria: {it.category} | consulta: {it.query}")
        data = it.model_dump(exclude_none=True, exclude_defaults=True)
        for key in (
            "price", "brands", "excluded_brands", "models", "use_cases", "profile_context",
            "required_features", "preferred_features", "excluded_features", "condition",
        ):
            if key in data:
                p(f"   {key}: {data[key]}")

    if result.search_plan is not None and result.search_plan.queries:
        p("\n🔎 Consultas enviadas ao eBay")
        for q in result.search_plan.queries:
            sq = q.query
            price = f" | preço máx. US$ {sq.max_price_usd}" if sq.max_price_usd is not None else ""
            p(f"   - [{q.role}] q=\"{sq.query_text}\"{price}")

    if result.status is ExecutionStatus.CLARIFICATION_NEEDED:
        p(f"\n❓ Esclarecimento necessário: {result.clarification_question}")
    elif result.status is ExecutionStatus.ERROR and result.error is not None:
        p(f"\n❌ Erro em '{result.error.node}' [{result.error.code}]: {result.error.safe_message}")
    elif result.status in STATUS_MESSAGES:
        p(f"\n⚠️  {STATUS_MESSAGES[result.status]}")

    rk = result.ranking_result
    if rk is not None and rk.ranked_groups:
        p(f"\n🏆 Ranking (perfil: {rk.active_profile_id}, categoria: {rk.detected_category})")
        if rk.relaxed:
            p("   (preferências foram relaxadas para obter resultados)")
        for group in rk.ranked_groups[:top]:
            ex = group.explanation
            rep = group.representative_offer
            p(f"\n#{group.rank}  {group.canonical_title}")
            p(f"    nota {group.score_breakdown.final_score:.3f} | {group.approval_state.value} | {group.offer_count} oferta(s)")
            p(f"    preço: {_fmt_price(rep)}")
            p(f"    {ex.summary}")
            for r in ex.reasons[:4]:
                p(f"    + {r}")
            for t in ex.tradeoffs[:2]:
                p(f"    ~ {t}")
            for w in (*ex.warnings, *ex.missing_data)[:3]:
                p(f"    ! {w}")
            for n in ex.relaxation_notes[:2]:
                p(f"    ↺ {n}")
            if rep.candidate.item_web_url:
                p(f"    🔗 {rep.candidate.item_web_url}")
            if show_offers and group.offer_count > 1:
                for off in group.offers:
                    mark = "★" if off.is_best_offer_in_group else " "
                    p(f"      {mark} oferta {off.item_id}: {_fmt_price(off)}")
        if rk.rejected_count:
            p(f"\n🚫 {rk.rejected_count} candidato(s) rejeitado(s) por critérios obrigatórios.")

    m = result.metrics
    if m is not None:
        p("\n📊 Métricas")
        p(f"   status: {result.status.value} | nós: {' → '.join(m.executed_nodes)}")
        p(
            f"   tempo total: {m.total_duration_ms:.0f} ms | chamadas: LLM={m.llm_calls_used}, "
            f"eBay search={m.search_calls_used}, getItem={m.get_item_calls_used}"
        )
        p(
            f"   candidatos={m.candidate_count}, produtos únicos={m.unique_products_count}, "
            f"ofertas elegíveis={m.eligible_offers_count}, rejeitados={m.rejected_count}, "
            f"relaxamentos={m.relaxation_count}"
        )
        slow = sorted(m.node_durations_ms.items(), key=lambda kv: -kv[1])
        p("   por nó: " + ", ".join(f"{k}={v:.0f}ms" for k, v in slow))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Busca ponta a ponta do BuscaAI no terminal.")
    parser.add_argument("text", nargs="?", help="Pedido em linguagem natural (se omitido, será perguntado)")
    parser.add_argument("--profile", choices=PROFILES, help="Perfil de ranking (padrão: inferido do pedido)")
    parser.add_argument("--budget-brl", type=Decimal, help="Orçamento máximo explícito em R$")
    parser.add_argument("--limit", type=int, default=30, help="Candidatos pedidos ao eBay por consulta (padrão 30)")
    parser.add_argument("--top", type=int, default=5, help="Quantos produtos mostrar (padrão 5)")
    parser.add_argument("--show-offers", action="store_true", help="Lista todas as ofertas de cada produto")
    parser.add_argument(
        "--embeddings",
        choices=("real", "stub"),
        default="real",
        help="real = modelo configurado no .env; stub = determinístico, sem download (só para testar o fluxo)",
    )
    parser.add_argument("--no-interactive", dest="interactive", action="store_false", help="Não responde esclarecimentos")
    parser.add_argument("--demo", action="store_true", help="Modo offline com Gemini/eBay simulados (sem chaves)")
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    deps: OrchestrationDependencies | None = None,
    ask: Callable[[str], str] = input,
) -> int:
    args = build_parser().parse_args(argv)
    closers: list[Callable[[], None]] = []

    text = args.text
    if not text:
        try:
            text = ask("O que você procura? > ").strip()
        except EOFError:
            text = ""
        if not text:
            print("Nenhum pedido informado.", file=sys.stderr)
            return 2

    try:
        if deps is None:
            if args.demo:
                deps = build_demo_dependencies()
                print("🧪 Modo demo: Gemini e eBay simulados, embeddings determinísticos.", file=sys.stderr)
            else:
                settings = load_settings(load_dotenv_file=True)
                logger = configure_logging(settings.log_level, stream=sys.stderr, logger_name="buscai.e2e")
                deps, closers = build_live_dependencies(settings, embeddings=args.embeddings, logger=logger)
                if args.embeddings == "real":
                    print("⏳ Carregando modelo de embeddings (o 1º uso faz download)...", file=sys.stderr)

        orchestrator = SearchOrchestrator(deps)
        result = run_with_clarification(
            orchestrator,
            text,
            budget_brl=args.budget_brl,
            profile_id=args.profile,
            limit=args.limit,
            interactive=args.interactive,
            ask=ask,
        )
        print_result(result, top=args.top, show_offers=args.show_offers)
    except ConfigurationError as exc:
        print(f"Configuração: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"Falha inesperada: {exc.__class__.__name__}: {exc}", file=sys.stderr)
        return 1
    finally:
        for close in closers:
            try:
                close()
            except Exception:
                pass

    return 0 if result.status in (ExecutionStatus.SUCCESS, ExecutionStatus.CLARIFICATION_NEEDED) else 1


if __name__ == "__main__":
    raise SystemExit(main())