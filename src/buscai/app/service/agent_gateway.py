"""Ponte entre a interface Streamlit e o motor/API do BuscaAI (v0.2.0).

Suporta configuração via variáveis de ambiente (``.env`` / servidor) E via
``st.secrets`` (painel Secrets do Streamlit Community Cloud), com três modos:
- ``demo``: catálogo sintético offline passando pelo pipeline real (0 cota externa).
- ``direct``: ``SearchOrchestrator`` em memória (Gemini + eBay + Embeddings).
- ``api``: cliente HTTP ``POST /v1/chat`` autenticado com ``X-API-Key``.
- ``auto`` (padrão): usa ``api`` se ``BUSCAAI_API_URL`` estiver definida, ``direct`` se
  credenciais Gemini + eBay estiverem válidas, ou ``demo`` caso contrário.

Suporta ainda chave opcional ``BUSCAAI_ADMIN_PASSCODE`` para permitir que o
apresentador ative o modo real apenas na sua própria sessão em uma URL pública
mantida em ``BUSCAAI_UI_MODE=demo``.
"""

from __future__ import annotations

import importlib.util
import logging
import os
import re
import secrets
import threading
import uuid
from collections.abc import Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, replace
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

import httpx
import numpy as np
from dotenv import load_dotenv
from pydantic import ValidationError

from buscai.advisor import (
    ProductQAResult,
    ToolRoutingDecision,
    answer_product_question_deterministic,
    build_product_rag_context,
    compare_product_groups,
    generate_grounded_ranking_summary,
    resolve_product_reference,
    route_turn_deterministic,
    route_turn_with_function_calling,
)
from buscai.advisor.agent_tools import answer_lightest_product
from buscai.api.chat import (
    SAFE_ASSISTANT_SUMMARIES,
    build_chat_response,
    sanitize_conversation_history,
    summarize_chat_turn,
)
from buscai.api.errors import map_orchestration_error
from buscai.api.schemas import (
    MAX_HTTP_CHAT_HISTORY_MESSAGE_LENGTH,
    MAX_HTTP_CHAT_HISTORY_MESSAGES,
    MAX_HTTP_CHAT_HISTORY_TOTAL_CHARS,
    MAX_HTTP_CHAT_MESSAGE_LENGTH,
    ChatHistoryMessage,
    ChatRequest,
    ChatResponse,
    normalize_chat_text,
)
from buscai.app.service.demo_provider import build_demo_orchestrator
from buscai.app.service.chat_state import (
    ChatState,
    CompletedSearch,
    Fact,
    HistoryTurn,
    PendingSearch,
    ResultDetails,
    transition,
    value as criterion_value,
)
from buscai.catalog_registry import load_default_registry
from buscai.config import Settings, is_placeholder_secret, load_settings
from buscai.observability import configure_logging
from buscai.orchestration import (
    ExecutionStatus,
    OrchestrationDependencies,
    SearchOrchestrator,
    StepProgressCallback,
    TracingPolicyViolationError,
    ensure_tracing_disabled,
)
from buscai.pricing import CurrencyConverter, build_exchange_rate_provider
from buscai.ranking.pipeline import RankingPipeline
from buscai.search.ebay_auth import EbayOAuthClient
from buscai.search.ebay_backend import EbayLiveBackend
from buscai.search.query_builder import QueryBuilder
from buscai.search.quota import QuotaGuard, RequestCallBudget
from buscai.semantic.embeddings import (
    DeterministicStubEmbeddingProvider,
    EmbeddingError,
    EmbeddingModelInfo,
    EmbeddingProvider,
    EmbeddingService,
    FastEmbedEmbeddingProvider,
    SentenceTransformerEmbeddingProvider,
)
from buscai.semantic.pipeline import SemanticSearchProcessor
from buscai.validation.pipeline import ValidationPipeline
from userintent.chat_criteria import apply_explicit_chat_criteria, mentions_brand, normalize, read_criteria
from userintent.llm import IntentExtractor
from userintent.schema import UserIntent

GatewayMode = Literal["api", "direct", "demo"]
ReplyKind = Literal["clarification", "results", "no_results", "tool_answer", "updated", "error", "ignored"]

VALID_UI_MODES = frozenset({"auto", "api", "direct", "demo"})
_REPO_ROOT = Path(__file__).resolve().parents[4]
_CHAT_FIELD = re.compile(
    r"(?:body\.)?(?:message|budget_brl|profile_id|limit|conversation_history(?:\.[0-9]{1,3}(?:\.(?:content|role))?)?)"
)


@dataclass(frozen=True)
class AgentReply:
    """Resposta padronizada entregue à interface Streamlit."""

    kind: ReplyKind
    text: str | None = None
    payload: ChatResponse | None = None
    mode: GatewayMode = "demo"
    mode_label: str = "Modo Demo"
    tool_used: str | None = None
    ai_summary: str | None = None

    @property
    def history_summary(self) -> str | None:
        if self.kind in ("error", "ignored"):
            return None
        if self.payload is not None:
            return summarize_chat_turn(self.payload.status)
        if self.kind == "clarification":
            return summarize_chat_turn("clarification_needed")
        if self.kind == "tool_answer" and self.tool_used:
            return summarize_chat_turn(self.tool_used)
        return None


@dataclass(frozen=True)
class GatewayRuntimeStatus:
    """Estado resolvido da flag de operação e disponibilidade de credenciais reais."""

    default_mode: GatewayMode
    effective_mode: GatewayMode
    mode_label: str
    live_credentials_ready: bool
    preferred_live_mode: Literal["direct", "api"]
    passcode_configured: bool


_CGROUP_MEMORY_PATHS: tuple[Path, ...] = (
    Path("/sys/fs/cgroup/memory.max"),
    Path("/sys/fs/cgroup/memory/memory.limit_in_bytes"),
)
_CLOUD_SAFE_RAM_THRESHOLD_BYTES = 1_610_612_736  # 1.5 GiB (Streamlit Community Cloud opera em ~1.0 GiB)


def _is_memory_constrained_container(
    environ: Mapping[str, str] | None = None,
    *,
    threshold_bytes: int = _CLOUD_SAFE_RAM_THRESHOLD_BYTES,
    cgroup_paths: Sequence[Path] = _CGROUP_MEMORY_PATHS,
) -> bool:
    """Detecta containers com teto rígido de RAM (ex.: Streamlit Cloud <= 1 GB) para evitar OOM-Kill."""
    env = environ if environ is not None else os.environ
    force_heavy = (env.get("BUSCAAI_FORCE_HEAVY_EMBEDDINGS") or "").strip().casefold()
    if force_heavy in {"1", "true", "yes", "on"}:
        return False

    if (env.get("STREAMLIT_SHARING_MODE") or "").strip():
        return True

    for path in cgroup_paths:
        with suppress(OSError, ValueError):
            if path.is_file():
                raw = path.read_text(encoding="utf-8").strip()
                if raw and raw != "max":
                    limit_bytes = int(raw)
                    if 0 < limit_bytes <= threshold_bytes:
                        return True
    return False


class _FallbackEmbeddingProvider:
    """Degrada com segurança para projeção bilíngue leve caso o modelo pesado falhe ao carregar."""

    def __init__(
        self,
        primary: EmbeddingProvider,
        fallback: EmbeddingProvider,
        *,
        logger: logging.Logger,
    ) -> None:
        self._primary = primary
        self._fallback = fallback
        self._logger = logger
        self._degraded = False

    def info(self) -> EmbeddingModelInfo:
        return self._fallback.info() if self._degraded else self._primary.info()

    def is_loaded(self) -> bool:
        return self._fallback.is_loaded() if self._degraded else self._primary.is_loaded()

    def embed_queries(self, texts: Sequence[str], *, batch_size: int = 32) -> np.ndarray:
        if self._degraded:
            return self._fallback.embed_queries(texts, batch_size=batch_size)
        try:
            return self._primary.embed_queries(texts, batch_size=batch_size)
        except (EmbeddingError, MemoryError) as exc:
            self._degraded = True
            self._logger.warning("embedding_fallback_activated: %s", type(exc).__name__)
            return self._fallback.embed_queries(texts, batch_size=batch_size)

    def embed_documents(self, texts: Sequence[str], *, batch_size: int = 32) -> np.ndarray:
        if self._degraded:
            return self._fallback.embed_documents(texts, batch_size=batch_size)
        try:
            return self._primary.embed_documents(texts, batch_size=batch_size)
        except (EmbeddingError, MemoryError) as exc:
            self._degraded = True
            self._logger.warning("embedding_fallback_activated: %s", type(exc).__name__)
            return self._fallback.embed_documents(texts, batch_size=batch_size)


def _build_safe_embedding_service(
    settings: Settings,
    logger: logging.Logger,
    *,
    environ: Mapping[str, str] | None = None,
) -> EmbeddingService:
    """Seleciona o provedor de embeddings disponível respeitando limites de RAM em nuvem."""
    stub_provider = DeterministicStubEmbeddingProvider(model_name=settings.embedding_model_name)
    if settings.embedding_backend == "stub" or _is_memory_constrained_container(environ):
        return EmbeddingService(
            stub_provider,
            batch_size=settings.embedding_batch_size,
            logger=logger,
        )

    primary: EmbeddingProvider | None = None
    if settings.embedding_backend == "sentence_transformers":
        if importlib.util.find_spec("sentence_transformers") is not None:
            primary = SentenceTransformerEmbeddingProvider(
                model_name=settings.embedding_model_name,
                cache_folder=settings.embedding_cache_dir,
                local_files_only=settings.embedding_local_files_only,
            )
        elif importlib.util.find_spec("fastembed") is not None:
            primary = FastEmbedEmbeddingProvider(
                model_name=settings.embedding_model_name,
                cache_dir=settings.embedding_cache_dir,
            )
    else:
        if importlib.util.find_spec("fastembed") is not None:
            primary = FastEmbedEmbeddingProvider(
                model_name=settings.embedding_model_name,
                cache_dir=settings.embedding_cache_dir,
            )
        elif importlib.util.find_spec("sentence_transformers") is not None:
            primary = SentenceTransformerEmbeddingProvider(
                model_name=settings.embedding_model_name,
                cache_folder=settings.embedding_cache_dir,
                local_files_only=settings.embedding_local_files_only,
            )

    if primary is None:
        return EmbeddingService(
            stub_provider,
            batch_size=settings.embedding_batch_size,
            logger=logger,
        )
    return EmbeddingService(
        _FallbackEmbeddingProvider(primary, stub_provider, logger=logger),
        batch_size=settings.embedding_batch_size,
        logger=logger,
    )


class _DirectChatExtractor(IntentExtractor):
    """Apply UI criteria only in the local runtime, outside the public API."""

    def extract(
        self, user_text: str, *,
        conversation_history: Sequence[Mapping[str, str]] | None = None,
        request_id: str | None = None,
    ) -> UserIntent:
        extracted = super().extract(user_text, conversation_history=conversation_history, request_id=request_id)
        return apply_explicit_chat_criteria(extracted, user_text, conversation_history)


class _DirectRuntimeCache:
    """Mantém clientes OAuth/Embeddings vivos em memória sem cachear anúncios."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._orchestrator: SearchOrchestrator | None = None
        self._converter: CurrencyConverter | None = None
        self._search_backend: EbayLiveBackend | None = None
        self._closables: list[Any] = []
        self._fingerprint: tuple[object, ...] | None = None

    def get_or_create(
        self,
        settings: Settings,
        *,
        environ: Mapping[str, str] | None = None,
    ) -> tuple[SearchOrchestrator, CurrencyConverter]:
        constrained = _is_memory_constrained_container(environ)
        fp = (
            settings.gemini_model,
            settings.ebay_client_id,
            settings.ebay_marketplace_id,
            settings.ebay_daily_quota_limit,
            settings.usd_brl_rate,
            settings.usd_brl_ptax_enabled,
            settings.usd_brl_ptax_ttl_seconds,
            settings.embedding_model_name,
            settings.embedding_backend,
            constrained,
        )
        with self._lock:
            if self._orchestrator is not None and self._converter is not None and self._fingerprint == fp:
                return self._orchestrator, self._converter

            self.close_unlocked()
            logger = configure_logging(settings.log_level, logger_name="buscai.ui")
            rate_provider = build_exchange_rate_provider(
                settings,
                allow_live_ptax=True,
                logger=logger,
            )
            converter = CurrencyConverter(rate_provider)
            registry = load_default_registry()
            quota_guard = QuotaGuard(daily_limit=settings.ebay_daily_quota_limit, logger=logger)
            oauth_client = EbayOAuthClient.from_settings(settings, logger=logger)
            ebay_backend = EbayLiveBackend(
                oauth_client=oauth_client,
                quota_guard=quota_guard,
                default_marketplace_id=settings.ebay_marketplace_id,
                logger=logger,
            )
            embedding_service = _build_safe_embedding_service(settings, logger, environ=environ)
            query_builder = QueryBuilder(
                currency_converter=converter,
                marketplace_id=settings.ebay_marketplace_id,
            )
            deps = OrchestrationDependencies(
                extractor=_DirectChatExtractor.from_settings(settings, logger=logger),
                query_builder=query_builder,
                search_backend=ebay_backend,
                semantic_processor=SemanticSearchProcessor(embedding_service, logger=logger),
                validation_pipeline=ValidationPipeline(
                    registry=registry,
                    currency_converter=converter,
                    search_backend=ebay_backend,
                    query_builder=query_builder,
                    logger=logger,
                ),
                ranking_pipeline=RankingPipeline(converter=converter, profile_registry=registry),
                quota_guard=quota_guard,
                logger=logger,
            )
            self._orchestrator = SearchOrchestrator(deps)
            self._converter = converter
            self._search_backend = ebay_backend
            self._closables = [ebay_backend, oauth_client]
            if hasattr(rate_provider, "close"):
                self._closables.append(rate_provider)
            self._fingerprint = fp
            return self._orchestrator, self._converter

    def get_live_backend(
        self,
        settings: Settings,
        *,
        environ: Mapping[str, str] | None = None,
    ) -> EbayLiveBackend:
        self.get_or_create(settings, environ=environ)
        assert self._search_backend is not None
        return self._search_backend

    def close_unlocked(self) -> None:
        for resource in self._closables:
            close_fn = getattr(resource, "close", None)
            if callable(close_fn):
                with suppress(Exception):
                    close_fn()
        self._closables.clear()
        self._orchestrator = None
        self._converter = None
        self._search_backend = None
        self._fingerprint = None


_DIRECT_RUNTIME = _DirectRuntimeCache()


def _read_streamlit_secrets() -> dict[str, str]:
    """Lê chaves planas de st.secrets (Streamlit Cloud) sem falhar quando ausente."""
    extracted: dict[str, str] = {}
    with suppress(Exception):
        import streamlit as st

        for key, value in st.secrets.items():
            if isinstance(value, bool):
                extracted[str(key)] = "true" if value else "false"
            elif isinstance(value, (str, int, float)):
                extracted[str(key)] = str(value)
    return extracted


def _load_effective_environ(environ: Mapping[str, str] | None = None) -> Mapping[str, str]:
    if environ is not None:
        return environ
    dotenv_path = _REPO_ROOT / ".env"
    if dotenv_path.is_file():
        load_dotenv(dotenv_path=dotenv_path, override=False)
    merged: dict[str, str] = _read_streamlit_secrets()
    merged.update(os.environ)
    return merged


def _resolve_ui_api_key(settings: Settings, env: Mapping[str, str]) -> str | None:
    explicit = (env.get("BUSCAAI_UI_API_KEY") or "").strip()
    if explicit and not is_placeholder_secret(explicit):
        return explicit
    for secret in settings.api_keys:
        val = secret.get_secret_value()
        if not is_placeholder_secret(val):
            return val
    return None


def _mode_label_for(mode: GatewayMode) -> str:
    if mode == "api":
        return "API HTTP (/v1/chat)"
    if mode == "direct":
        return "Pipeline Real (Gemini + eBay)"
    return "Modo Demo (Mock)"


def verify_admin_passcode(
    candidate: str,
    *,
    environ: Mapping[str, str] | None = None,
) -> bool:
    """Valida em tempo constante a senha de apresentador (BUSCAAI_ADMIN_PASSCODE)."""
    if not isinstance(candidate, str) or not candidate.strip():
        return False
    env = _load_effective_environ(environ)
    expected = (env.get("BUSCAAI_ADMIN_PASSCODE") or "").strip()
    if not expected or is_placeholder_secret(expected):
        return False
    return secrets.compare_digest(candidate.strip().encode("utf-8"), expected.encode("utf-8"))


def inspect_gateway_status(
    settings: Settings | None = None,
    *,
    mode_override: GatewayMode | None = None,
    environ: Mapping[str, str] | None = None,
) -> GatewayRuntimeStatus:
    """Inspeciona o modo padrão, eventual override de sessão e prontidão das chaves reais."""
    env = _load_effective_environ(environ)
    active_settings = settings or load_settings(environ=env)

    api_url = (env.get("BUSCAAI_API_URL") or "").strip()
    api_ready = bool(api_url and _resolve_ui_api_key(active_settings, env))
    direct_ready = bool(active_settings.is_gemini_configured and active_settings.is_ebay_configured)
    live_ready = api_ready or direct_ready
    preferred_live: Literal["direct", "api"] = "api" if api_url else "direct"

    raw_passcode = (env.get("BUSCAAI_ADMIN_PASSCODE") or "").strip()
    passcode_ok = bool(raw_passcode and not is_placeholder_secret(raw_passcode))

    default_mode, _ = resolve_gateway_mode(active_settings, environ=env)
    effective_mode = mode_override if mode_override in ("demo", "direct", "api") else default_mode
    return GatewayRuntimeStatus(
        default_mode=default_mode,
        effective_mode=effective_mode,
        mode_label=_mode_label_for(effective_mode),
        live_credentials_ready=live_ready,
        preferred_live_mode=preferred_live,
        passcode_configured=passcode_ok,
    )


def resolve_gateway_mode(
    settings: Settings | None = None,
    *,
    mode_override: GatewayMode | None = None,
    environ: Mapping[str, str] | None = None,
) -> tuple[GatewayMode, str]:
    """Determina o modo ativo da UI e um rótulo descritivo seguro para exibição."""
    if mode_override in ("demo", "direct", "api"):
        return mode_override, _mode_label_for(mode_override)

    env = _load_effective_environ(environ)
    active_settings = settings or load_settings(environ=env)

    raw_mode = (env.get("BUSCAAI_UI_MODE") or "").strip().lower()
    legacy_mock = (env.get("BUSCAAI_USE_MOCK") or "").strip()

    if raw_mode and raw_mode not in VALID_UI_MODES:
        raw_mode = "auto"

    if not raw_mode:
        if legacy_mock == "1":
            return "demo", "Modo Demo (BUSCAAI_USE_MOCK=1)"
        raw_mode = "auto"

    if raw_mode == "demo":
        return "demo", "Modo Demo (Mock)"
    if raw_mode == "api":
        return "api", "API HTTP (/v1/chat)"
    if raw_mode == "direct":
        return "direct", "Pipeline Real (Gemini + eBay)"

    api_url = (env.get("BUSCAAI_API_URL") or "").strip()
    if api_url:
        return "api", "API HTTP (/v1/chat)"
    if active_settings.is_gemini_configured and active_settings.is_ebay_configured:
        return "direct", "Pipeline Real (Gemini + eBay)"
    return "demo", "Modo Demo (Mock)"


def _format_brl_plain(amount: Decimal) -> str:
    quantized = Decimal(str(amount)).quantize(Decimal("0.01"))
    formatted = f"{quantized:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {formatted}"


def _humanize_empty_or_rejected_message(chat_resp: ChatResponse) -> str:
    """Converte status vazios/rejeitados da API em orientações claras e sem jargão técnico."""
    sr = chat_resp.search_results
    ctx = chat_resp.conversation_context
    category = (
        (ctx.detected_category if ctx and ctx.detected_category else None)
        or (sr.detected_category if sr and sr.detected_category else None)
    )
    budget_brl = ctx.applied_budget_brl if ctx is not None else None
    cat_part = f" de {category}" if category else ""

    if chat_resp.status == "all_rejected":
        rejected_n = sr.rejected_count if sr and sr.rejected_count else 0
        count_txt = (
            f"Encontrei {rejected_n} anúncio" + ("s" if rejected_n > 1 else "") + f"{cat_part}"
            if rejected_n > 0
            else f"Encontrei alguns anúncios{cat_part}"
        )
        if budget_brl is not None:
            return (
                f"{count_txt}, mas nenhum cabia no limite de {_format_brl_plain(budget_brl)} "
                "com todas as características que você pediu. "
                "Quer tentar um valor máximo um pouco maior ou abrir mão de algum detalhe?"
            )
        return (
            f"{count_txt}, mas nenhum reunia exatamente tudo o que você pediu ao mesmo tempo. "
            "Se quiser, tente flexibilizar a marca, o modelo ou algum detalhe específico."
        )

    return (
        f"Não encontrei ofertas disponíveis{cat_part} com essa combinação no momento. "
        "Tente buscar com menos filtros de uma vez ou usar termos mais gerais."
    )


def _chat_response_to_reply(
    chat_resp: ChatResponse,
    *,
    mode: GatewayMode,
    mode_label: str,
) -> AgentReply:
    if chat_resp.status == "clarification_needed" or chat_resp.clarification_needed:
        return AgentReply(
            kind="clarification",
            text=chat_resp.clarification_question or chat_resp.assistant_message,
            payload=chat_resp,
            mode=mode,
            mode_label=mode_label,
        )
    if chat_resp.status == "ok" and chat_resp.search_results and chat_resp.search_results.products:
        return AgentReply(
            kind="results",
            text=chat_resp.assistant_message,
            payload=chat_resp,
            mode=mode,
            mode_label=mode_label,
        )
    return AgentReply(
        kind="no_results",
        text=_humanize_empty_or_rejected_message(chat_resp),
        payload=chat_resp,
        mode=mode,
        mode_label=mode_label,
    )


def _normalize_inputs(
    message_or_history: str | Sequence[str],
    conversation_history: Sequence[Mapping[str, str]] | None,
) -> tuple[str, Sequence[Mapping[str, str]]]:
    if isinstance(message_or_history, str):
        return normalize_chat_text(message_or_history), conversation_history or ()

    non_empty = [text for item in message_or_history if (text := normalize_chat_text(item))]
    if not non_empty:
        return "", ()
    return non_empty[-1], [{"role": "user", "content": text} for text in non_empty[:-1]]


def _pack_history(
    history: Sequence[Mapping[str, str]], settings: Settings
) -> list[ChatHistoryMessage]:
    """Retém os blocos recentes que cabem juntos, sem cortar texto do usuário."""
    max_count = min(settings.chat_max_history_messages, MAX_HTTP_CHAT_HISTORY_MESSAGES)
    if max_count == 0:
        return []
    max_entry = min(settings.chat_max_message_chars, MAX_HTTP_CHAT_HISTORY_MESSAGE_LENGTH)
    max_total = min(settings.chat_max_history_total_chars, MAX_HTTP_CHAT_HISTORY_TOTAL_CHARS)

    blocks: list[list[tuple[Literal["user", "assistant"], str]]] = []
    for turn in history:
        raw_role = turn.get("role")
        raw_content = turn.get("content")
        if not isinstance(raw_role, str) or not isinstance(raw_content, str):
            continue
        role = raw_role.strip().lower()
        content = normalize_chat_text(raw_content)
        if role == "user" and content:
            blocks.append([("user", content)])
        elif role == "assistant" and blocks and content in SAFE_ASSISTANT_SUMMARIES:
            blocks[-1].append(("assistant", content))

    retained = []
    remaining_count = max_count
    remaining_chars = max_total
    for block in reversed(blocks):
        block_length = sum(len(content) for _, content in block)
        if (
            len(block) > remaining_count
            or block_length > remaining_chars
            or any(len(content) > max_entry for _, content in block)
        ):
            break
        retained.append(block)
        remaining_count -= len(block)
        remaining_chars -= block_length

    return [
        ChatHistoryMessage(role=role, content=content)
        for block in reversed(retained)
        for role, content in block
    ]


def _remote_validation_message(resp: httpx.Response) -> str:
    try:
        payload = resp.json()
    except ValueError:
        payload = None
    field = None
    if isinstance(payload, dict):
        error = payload.get("error")
        details = error.get("details") if isinstance(error, dict) else payload.get("detail")
        if isinstance(details, list):
            for detail in details:
                if not isinstance(detail, dict):
                    continue
                candidate = detail.get("field")
                location = detail.get("loc")
                if isinstance(location, list) and all(isinstance(part, (str, int)) for part in location):
                    candidate = ".".join(str(part) for part in location)
                if isinstance(candidate, str) and _CHAT_FIELD.fullmatch(candidate):
                    field = candidate
                    break
    desc = f" no campo {field}" if field else ""
    if field and field.removeprefix("body.").startswith("conversation_history"):
        action = "Inicie uma nova busca e inclua os critérios que deseja manter."
    else:
        action = "Revise os critérios e os filtros antes de tentar novamente."
    return f"A API rejeitou a entrada{desc} (HTTP 422). {action}"


def _notify_step(
    on_step: StepProgressCallback | None,
    step_code: str,
    label: str,
) -> None:
    if on_step is not None:
        with suppress(Exception):
            on_step(step_code, label)


def _call_http_api(
    request_payload: ChatRequest,
    *,
    settings: Settings,
    env: Mapping[str, str],
    mode_label: str,
    http_client: httpx.Client | None = None,
    on_step: StepProgressCallback | None = None,
) -> AgentReply:
    base_url = (env.get("BUSCAAI_API_URL") or "http://127.0.0.1:8000").strip().rstrip("/")
    if not base_url.startswith(("http://", "https://")):
        return AgentReply(
            kind="error",
            text="BUSCAAI_API_URL inválida. Use um endereço iniciado por http:// ou https://.",
            mode="api",
            mode_label=mode_label,
        )

    api_key = _resolve_ui_api_key(settings, env)
    if not api_key:
        return AgentReply(
            kind="error",
            text=(
                "Chave de autenticação não configurada para o modo API. "
                "Defina BUSCAAI_UI_API_KEY ou BUSCAAI_API_KEYS no ambiente/Secrets."
            ),
            mode="api",
            mode_label=mode_label,
        )

    headers = {
        "X-API-Key": api_key,
        "X-Request-ID": f"ui-{uuid.uuid4().hex[:12]}",
    }
    body = request_payload.model_dump(mode="json", exclude_none=True)
    _notify_step(on_step, "search_products", "Consultando ofertas ao vivo e validando critérios na API")

    try:
        if http_client is not None:
            resp = http_client.post(f"{base_url}/v1/chat", headers=headers, json=body, timeout=60.0)
        else:
            with httpx.Client(timeout=60.0) as client:
                resp = client.post(f"{base_url}/v1/chat", headers=headers, json=body)
    except httpx.HTTPError:
        return AgentReply(
            kind="error",
            text=f"Não foi possível conectar à API do BuscaAI em {base_url}. Verifique se o servidor está ativo.",
            mode="api",
            mode_label=mode_label,
        )

    _notify_step(on_step, "rank_candidates", "Organizando notas (0–100) e recomendações")

    if resp.status_code == 200:
        try:
            chat_resp = ChatResponse.model_validate(resp.json())
        except ValueError:
            return AgentReply("error", "A API retornou uma resposta inválida.", mode="api", mode_label=mode_label)
        return _chat_response_to_reply(chat_resp, mode="api", mode_label=mode_label)

    if resp.status_code == 422:
        return AgentReply(kind="error", text=_remote_validation_message(resp), mode="api", mode_label=mode_label)

    error_msg = f"A API retornou HTTP {resp.status_code}."
    with suppress(Exception):
        err_json = resp.json()
        if isinstance(err_json, dict) and isinstance(err_json.get("error"), dict):
            msg = err_json["error"].get("message")
            if isinstance(msg, str) and msg.strip():
                error_msg = msg.strip()
    return AgentReply(kind="error", text=error_msg, mode="api", mode_label=mode_label)


def _run_orchestrator_turn(
    orchestrator: SearchOrchestrator,
    converter: CurrencyConverter,
    request_payload: ChatRequest,
    *,
    mode: GatewayMode,
    mode_label: str,
    on_step: StepProgressCallback | None = None,
) -> AgentReply:
    try:
        ensure_tracing_disabled()
    except TracingPolicyViolationError:
        return AgentReply(
            kind="error",
            text="Execução bloqueada: desative variáveis externas de tracing (LANGSMITH/LANGCHAIN) no ambiente.",
            mode=mode,
            mode_label=mode_label,
        )

    request_id = f"ui-{uuid.uuid4().hex[:12]}"
    effective_limit = request_payload.limit or 10
    retrieval_limit = max(30, effective_limit)
    sanitized_history = sanitize_conversation_history(
        request_payload.conversation_history,
        request_payload.message,
    )

    result = orchestrator.run(
        request_payload.message,
        budget_brl=request_payload.budget_brl,
        profile_id=request_payload.profile_id,
        limit=retrieval_limit,
        request_id=request_id,
        conversation_history=sanitized_history,
        on_step=on_step,
    )

    if result.status == ExecutionStatus.ERROR:
        mapped = map_orchestration_error(result.error)
        return AgentReply(kind="error", text=mapped.message, mode=mode, mode_label=mode_label)

    if result.status == ExecutionStatus.INVALID_PLAN:
        return AgentReply(
            kind="no_results",
            text=(
                "Ainda não consegui entender exatamente qual produto você procura. "
                "Pode me dizer o nome do item, como pretende usar e até quanto quer gastar?"
            ),
            mode=mode,
            mode_label=mode_label,
        )

    chat_resp = build_chat_response(
        result,
        request_id=request_id,
        limit=effective_limit,
        explicit_budget_brl=request_payload.budget_brl,
        converter=converter,
    )
    return _chat_response_to_reply(chat_resp, mode=mode, mode_label=mode_label)


def ask_product_rag_gateway(
    question: str,
    group_or_offer: Any,
    *,
    mode_override: GatewayMode | None = None,
    environ: Mapping[str, str] | None = None,
    genai_client: Any | None = None,
    on_step: StepProgressCallback | None = None,
    details: ResultDetails | None = None,
    call_budget: RequestCallBudget | None = None,
) -> ProductQAResult:
    """Responde pela ficha disponível, com enriquecimento direto sob orçamento e por geração."""
    env = _load_effective_environ(environ)
    settings = load_settings(environ=env)
    mode, _ = resolve_gateway_mode(settings, mode_override=mode_override, environ=env)

    _notify_step(on_step, "rag_lookup", "Consultando ficha técnica oficial do anúncio")
    context = build_product_rag_context(group_or_offer)
    _notify_step(on_step, "rag_verify", "Verificando as evidências na ficha do anúncio")
    local = answer_product_question_deterministic(question, context)
    if local.grounded_in_evidence or mode != "direct" or details is None:
        return local

    offers = getattr(group_or_offer, "offers", None) or [group_or_offer]
    representative = offers[0]
    item_id = getattr(representative, "item_id", None)
    if not isinstance(item_id, str) or not item_id.strip() or getattr(representative, "details_loaded", False):
        return local
    with details.lock:
        if item_id not in details.items:
            if not settings.is_ebay_configured or call_budget is None or not call_budget.remaining_get_item_calls:
                return local
            try:
                ensure_tracing_disabled(env)
                ensure_tracing_disabled()
            except TracingPolicyViolationError:
                return local.model_copy(update={"answer": f"{local.answer} Consulta externa bloqueada pelo tracing ativo."})
            details.items[item_id] = None
            try:
                backend = _DIRECT_RUNTIME.get_live_backend(settings, environ=env)
                details.items[item_id] = backend.get_item_details(item_id, budget=call_budget)
            except Exception as exc:
                logging.getLogger("buscai.ui").warning("rag_details_error: %s", type(exc).__name__)
        enriched = details.items[item_id]
    if enriched is None:
        return local.model_copy(update={"answer": f"{local.answer} Não foi possível obter a ficha completa nesta busca."})
    return answer_product_question_deterministic(
        question, build_product_rag_context(group_or_offer, enriched_candidate=enriched)
    )


def compare_products_gateway(group_a: Any, group_b: Any) -> str:
    """Compara dois produtos recomendados lado a lado."""
    return compare_product_groups(group_a, group_b)


def _tool_reply(
    decision: ToolRoutingDecision,
    active: Sequence[Any],
    *,
    mode: GatewayMode,
    label: str,
    env: Mapping[str, str],
    details: ResultDetails | None,
    call_budget: RequestCallBudget | None,
    on_step: StepProgressCallback | None,
    strict: bool,
) -> AgentReply | None:
    if decision.action == "buscar_catalogo":
        return None
    if decision.action == "clarify":
        return AgentReply("clarification", decision.clarification_text, mode=mode, mode_label=label, tool_used="clarify")
    first = resolve_product_reference(decision.ref_a, active)
    if decision.action == "comparar_produtos":
        second = resolve_product_reference(decision.ref_b, active)
        if decision.ref_a is None or decision.ref_b is None or first is None or second is None:
            return AgentReply("clarification", "Quais dois itens da lista atual você quer comparar?", mode=mode, mode_label=label)
        if first is second or (getattr(first, "product_group_id", None) is not None
                              and first.product_group_id == getattr(second, "product_group_id", None)):
            return AgentReply(
                "clarification" if strict else "tool_answer", "Você indicou o mesmo produto. Quais dois itens diferentes quer comparar?",
                mode=mode, mode_label=label, tool_used=decision.action,
            )
        answer = compare_product_groups(first, second)
    else:
        if first is None:
            return AgentReply("clarification", "Qual item da lista atual você quer consultar? Indique o número exibido.", mode=mode, mode_label=label)
        answer = ask_product_rag_gateway(
            decision.question or "", first, mode_override=mode, environ=env,
            on_step=on_step, details=details, call_budget=call_budget,
        ).answer
    return AgentReply("tool_answer", answer, mode=mode, mode_label=label, tool_used=decision.action)


def _prepare_criteria_history(
    facts: dict[str, Fact], history: Sequence[HistoryTurn], current: HistoryTurn, settings: Settings,
    *, mode: GatewayMode,
) -> list[ChatHistoryMessage] | None:
    """Try whole authentic blocks, then check their identities after packing and sanitization."""
    def compatible_turn(turn: HistoryTurn) -> bool:
        observed = {item.key: item for item in read_criteria(turn.text)}
        if "brand:*" in observed and "brand:*" not in facts and any(
            key.startswith("brand:") and fact.criterion.kind in {"requirement", "preference"} and fact.turn > turn.turn
            for key, fact in facts.items()
        ):
            observed.pop("brand:*")
        if any(key not in facts or item != facts[key].criterion for key, item in observed.items()):
            return False
        for key, fact in facts.items():
            if key in observed or not key.startswith("brand:") or fact.criterion.kind not in {"waiver", "exclusion"}:
                continue
            brand = fact.criterion.value
            if mentions_brand(turn.text, brand if isinstance(brand, str) else None):
                return False
        return True

    compatible = [turn for turn in history if compatible_turn(turn)]
    raw = []
    for turn in compatible:
        raw.append({"role": "user", "content": turn.text})
        if turn.summary:
            raw.append({"role": "assistant", "content": turn.summary})
    packed = _pack_history(raw, settings)
    packed_users = [item.content for item in packed if item.role == "user"]
    retained = compatible[len(compatible) - len(packed_users):]
    sanitized_users = [
        item["content"] for item in sanitize_conversation_history(packed, current.text) if item["role"] == "user"
    ]
    available = {
        turn.turn for turn, text in zip(retained, packed_users, strict=True)
        if text == turn.text and text in sanitized_users
    } | {current.turn}

    price_kinds = {
        facts[key].criterion.kind for key in ("ceiling", "floor")
        if key in facts and isinstance(facts[key].criterion.value, Decimal)
    }
    if price_kinds == {"preference", "requirement"}:
        return None  # The planner has one strictness flag for the entire range.

    for key, fact in facts.items():
        criterion = fact.criterion
        if key in {"ambiguous", "unsupported"}:
            return None
        if key == "profile" and criterion.kind != "waiver":
            continue
        if key == "ceiling" and criterion.kind == "requirement" and criterion.inclusive:
            continue  # Carried by the existing typed field.
        if mode == "api" and criterion.kind == "waiver":
            # It is a guard against replaying the obsolete source, not an active constraint.
            continue
        if key == "ceiling" and criterion.kind == "waiver" and fact.control:
            return None
        if not fact.control and fact.turn not in available:
            return None
    return packed


def _state_turn(
    state: ChatState, message: str, *, turn_id: int | None, active: Sequence[Any],
    result_generation: int | None, budget: Decimal | None, budget_changed: bool,
    profile: str | None, profile_changed: bool, settings: Settings,
    mode: GatewayMode, label: str, env: Mapping[str, str], limit: int,
    http_client: httpx.Client | None, genai_client: Any, on_step: StepProgressCallback | None,
    call_budget: RequestCallBudget | None,
) -> AgentReply:
    def reply(kind: ReplyKind, message: str | None = None) -> AgentReply:
        return AgentReply(kind, message, mode=mode, mode_label=label)

    with state.lock:
        turn = state.latest_turn + 1 if turn_id is None else turn_id
        if turn <= state.latest_turn:
            return reply("ignored")
        state.latest_turn = turn
        state.change_mode(mode)
        current = HistoryTurn(turn, message)
        eligible = active if state.references_valid and result_generation == state.generation else ()
        details = state.details
        if re.search(r"\bqual(?: deles| dos dois)? (?:e )?(?:[oa] )?mais leve\b", normalize(message)):
            answer = answer_lightest_product(message, eligible) if eligible else None
            if answer is None:
                return reply("clarification", "Quais itens da lista atual você quer comparar pelo peso?")
            output = AgentReply(
                "tool_answer", answer, mode=mode, mode_label=label,
                tool_used="comparar_produtos",
            )
            state.history = (*state.history, replace(current, summary=output.history_summary))
            return output
        decision = route_turn_deterministic(message, eligible)

        if decision.action == "buscar_catalogo":
            action = transition(
                state, message, turn, budget=budget, budget_changed=budget_changed,
                profile=profile, profile_changed=profile_changed,
            )
            history = state.history
            if not action.commit:
                return reply("clarification", action.text)
            if action.action in ("clarify", "update"):
                if action.scope_changed:
                    state.invalidate_references()
                    state.results_stale = state.completed is not None
                output = reply("clarification" if action.action == "clarify" else "updated", action.text)
                state.facts = action.facts
                state.history = (*history, replace(current, summary=output.history_summary))
                state.pending = PendingSearch(action.facts, action.reason) if action.reason else None
                return output
            completed = state.completed.facts if state.completed and not action.scope_changed else {}
            unconfirmed = [
                str(fact.criterion.value) for key, fact in action.facts.items()
                if fact.turn != turn and key not in {"category", "use", "profile"}
                and fact.criterion.kind != "waiver"
                and not (key == "ceiling" and fact.criterion.kind == "requirement" and fact.criterion.inclusive)
                and fact != completed.get(key)
            ]
            if mode == "api" and unconfirmed:
                return reply(
                    "clarification",
                    "Inclua no pedido atual os critérios novos que quer aplicar: " + ", ".join(unconfirmed) + ".",
                )
            packed = _prepare_criteria_history(action.facts, history, current, settings, mode=mode)
            if packed is None:
                output = reply(
                    "clarification",
                    "Reúna na mesma mensagem o produto e os requisitos, exclusões e dispensas que ainda valem. "
                    "Assim posso confirmar quais critérios entram na busca.",
                )
                if not action.scope_changed:
                    state.facts = action.facts
                    state.history = (*history, replace(current, summary=output.history_summary))
                    state.pending = PendingSearch(action.facts, "restate")
                return output
            if action.scope_changed:
                state.invalidate_references()
                state.results_stale = state.completed is not None
        else:
            action = None
            packed = None

    if action is None:
        local_output = _tool_reply(
            decision, eligible, mode=mode, label=label, env=env, details=details,
            call_budget=call_budget, on_step=on_step, strict=True,
        )
        with state.lock:
            if turn != state.latest_turn or state.mode != mode:
                return reply("ignored")
            if local_output and local_output.kind == "tool_answer":
                state.history = (*state.history, replace(current, summary=local_output.history_summary))
            return local_output or reply("clarification")

    assert packed is not None
    ceiling = criterion_value(action.facts, "ceiling")
    selected_profile = criterion_value(action.facts, "profile")
    typed_ceiling = (
        ceiling if isinstance(ceiling, Decimal)
        and action.facts["ceiling"].criterion.inclusive
        and action.facts["ceiling"].criterion.kind == "requirement"
        and (mode != "api" or budget_changed or action.facts["ceiling"].turn != turn)
        else None
    )
    output = _search_reply(
        message, packed,
        budget_brl=typed_ceiling,
        profile_id=selected_profile if isinstance(selected_profile, str) else None,
        limit=limit, settings=settings, mode=mode, mode_label=label, env=env,
        http_client=http_client, genai_client=genai_client, on_step=on_step,
    )
    with state.lock:
        if turn != state.latest_turn or state.mode != mode:
            return reply("ignored")
        if output.kind == "error":
            state.pending = PendingSearch(action.facts, "retry")
            if state.completed and state.references_valid:
                state.invalidate_references()
                state.results_stale = True
            return output
        state.facts = action.facts
        state.history = (*history, replace(current, summary=output.history_summary))
        if output.kind == "clarification":
            state.pending = PendingSearch(action.facts, "executor")
        elif output.kind in ("results", "no_results"):
            state.pending = None
            state.invalidate_references()
            response = output.payload.search_results if output.payload else None
            state.completed = CompletedSearch(turn, action.facts, output.kind == "results", response.profile_id if response else None)
            state.references_valid = output.kind == "results"
            state.results_stale = False
        return output


def ask_agent(
    message_or_history: str | Sequence[str],
    *,
    conversation_history: Sequence[Mapping[str, str]] | None = None,
    budget_brl: Decimal | None = None,
    profile_id: str | None = None,
    limit: int = 12,
    active_products: Sequence[Any] | None = None,
    mode_override: GatewayMode | None = None,
    environ: Mapping[str, str] | None = None,
    http_client: httpx.Client | None = None,
    genai_client: Any | None = None,
    on_step: StepProgressCallback | None = None,
    state: ChatState | None = None,
    turn_id: int | None = None,
    result_generation: int | None = None,
    budget_changed: bool = False,
    profile_changed: bool = False,
    call_budget: RequestCallBudget | None = None,

) -> AgentReply:
    """Executa um turno do Agente Orquestrador (Function Calling: buscar, comparar ou FAQ RAG)."""
    env = _load_effective_environ(environ)
    try:
        settings = load_settings(environ=env)
    except ValueError as exc:
        return AgentReply(
            kind="error",
            text=f"Configuração inválida no ambiente: {exc}",
            mode="demo",
            mode_label="Erro de Configuração",
        )

    mode, mode_label = resolve_gateway_mode(settings, mode_override=mode_override, environ=env)
    message, raw_history = _normalize_inputs(message_or_history, conversation_history)
    if not message:
        return AgentReply(
            kind="clarification",
            text="Conte qual produto você procura, para qual uso e até quanto pretende investir.",
            mode=mode,
            mode_label=mode_label,
        )

    max_message = min(settings.chat_max_message_chars, MAX_HTTP_CHAT_MESSAGE_LENGTH)
    if len(message) > max_message:
        return AgentReply(
            kind="error",
            text=f"A mensagem tem {len(message)} caracteres. Reescreva com até {max_message}, mantendo seus critérios.",
            mode=mode,
            mode_label=mode_label,
        )

    active = tuple(active_products or ())
    if state is not None:
        return _state_turn(
            state, message, turn_id=turn_id, active=active, result_generation=result_generation,
            budget=budget_brl, budget_changed=budget_changed, profile=profile_id, profile_changed=profile_changed,
            settings=settings, mode=mode, label=mode_label, env=env, limit=limit,
            http_client=http_client, genai_client=genai_client, on_step=on_step, call_budget=call_budget,
        )

    validated_history = _pack_history(raw_history, settings)
    decision = route_turn_deterministic(message, active)
    if mode == "direct" and decision.action == "buscar_catalogo" and active:
        try:
            ensure_tracing_disabled(env)
            ensure_tracing_disabled()
        except TracingPolicyViolationError:
            return _tracing_reply(mode, mode_label)
        decision = route_turn_with_function_calling(
            message, active, gemini_api_key=_gemini_key(settings),
            gemini_model=settings.gemini_model, genai_client=genai_client,
        )
    local = _tool_reply(
        decision, active, mode=mode, label=mode_label, env=env, details=None,
        call_budget=None, on_step=on_step, strict=False,
    )
    if local is not None:
        return local
    return _search_reply(
        message, validated_history, budget_brl=budget_brl, profile_id=profile_id,
        limit=limit, settings=settings, mode=mode, mode_label=mode_label, env=env,
        http_client=http_client, genai_client=genai_client, on_step=on_step,
    )


def _gemini_key(settings: Settings) -> str | None:
    if settings.is_gemini_configured and settings.gemini_api_key:
        return settings.gemini_api_key.get_secret_value()
    return None


def _tracing_reply(mode: GatewayMode, label: str) -> AgentReply:
    return AgentReply(
        "error", "Execução bloqueada: desative variáveis externas de tracing (LANGSMITH/LANGCHAIN) no ambiente.",
        mode=mode, mode_label=label,
    )


def _search_reply(
    message: str, validated_history: list[ChatHistoryMessage], *,
    budget_brl: Decimal | None, profile_id: str | None, limit: int,
    settings: Settings, mode: GatewayMode, mode_label: str, env: Mapping[str, str],
    http_client: httpx.Client | None, genai_client: Any, on_step: StepProgressCallback | None,
) -> AgentReply:
    if mode != "demo":
        _notify_step(on_step, "prepare_intent_and_plan", "Interpretando seu pedido e critérios técnicos")
    safe_limit = min(max(1, limit), settings.search_max_limit)
    try:
        chat_request = ChatRequest(
            message=message,
            conversation_history=validated_history,
            budget_brl=budget_brl,
            profile_id=profile_id,
            limit=safe_limit,
        )
    except ValidationError as exc:
        detail = exc.errors(include_input=False, include_url=False)[0]
        field = ".".join(str(part) for part in detail["loc"])
        return AgentReply(
            kind="error",
            text=f"Revise o campo {field}. {detail['msg']}",
            mode=mode,
            mode_label=mode_label,
        )

    if mode == "api":
        return _call_http_api(
            chat_request,
            settings=settings,
            env=env,
            mode_label=mode_label,
            http_client=http_client,
            on_step=on_step,
        )

    if mode == "direct":
        try:
            ensure_tracing_disabled(env)
            ensure_tracing_disabled()
        except TracingPolicyViolationError:
            return _tracing_reply(mode, mode_label)
        if not (settings.is_gemini_configured and settings.is_ebay_configured):
            missing: list[str] = []
            if not settings.is_gemini_configured:
                missing.append("GEMINI_API_KEY")
            if not settings.is_ebay_configured:
                missing.append("EBAY_CLIENT_ID e EBAY_CLIENT_SECRET")
            return AgentReply(
                kind="error",
                text=f"Modo real selecionado, mas faltam credenciais válidas: {', '.join(missing)}.",
                mode="direct",
                mode_label=mode_label,
            )
        try:
            orchestrator, converter = _DIRECT_RUNTIME.get_or_create(settings, environ=env)
            base_reply = _run_orchestrator_turn(
                orchestrator,
                converter,
                chat_request,
                mode="direct",
                mode_label=mode_label,
                on_step=on_step,
            )
            if (
                base_reply.kind == "results"
                and base_reply.payload is not None
                and base_reply.payload.search_results is not None
            ):
                _notify_step(on_step, "explain_results", "Preparando parecer sincero sobre as melhores opções")
                try:
                    ensure_tracing_disabled()
                except TracingPolicyViolationError:
                    return base_reply
                llm_note = generate_grounded_ranking_summary(
                    chat_request.message,
                    base_reply.payload.search_results.products,
                    gemini_api_key=_gemini_key(settings),
                    gemini_model=settings.gemini_model,
                    genai_client=genai_client,
                )
                return AgentReply(
                    kind=base_reply.kind,
                    text=base_reply.text,
                    payload=base_reply.payload,
                    mode=base_reply.mode,
                    mode_label=base_reply.mode_label,
                    tool_used="buscar_catalogo",
                    ai_summary=llm_note,
                )
            return base_reply
        except Exception as exc:
            logging.getLogger("buscai.ui").warning("direct_gateway_error: %s", type(exc).__name__)
            return AgentReply(
                kind="error",
                text="Ocorreu uma falha ao consultar os provedores externos. Verifique suas credenciais e conexão.",
                mode="direct",
                mode_label=mode_label,
            )

    demo_orchestrator, demo_converter = build_demo_orchestrator(
        usd_brl_rate=settings.usd_brl_rate,
        rate_updated_at=settings.usd_brl_rate_updated_at,
    )
    demo_reply = _run_orchestrator_turn(
        demo_orchestrator,
        demo_converter,
        chat_request,
        mode="demo",
        mode_label=mode_label,
        on_step=on_step,
    )
    return AgentReply(
        kind=demo_reply.kind,
        text=demo_reply.text,
        payload=demo_reply.payload,
        mode=demo_reply.mode,
        mode_label=demo_reply.mode_label,
        tool_used="clarify" if demo_reply.kind == "clarification" else "buscar_catalogo",
    )
