"""Camada conversacional stateless da Etapa 10: limites, sanitização de histórico e resposta PT-BR determinística."""

from __future__ import annotations

import re
from collections.abc import Sequence
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from buscai.api.errors import APIError
from buscai.api.schemas import (
    ChatConversationContextSchema,
    ChatHistoryMessage,
    ChatRequest,
    ChatResponse,
    RankedProductGroupSchema,
    SearchResponseSchema,
    build_search_response,
    normalize_chat_text,
)
from buscai.config import Settings
from buscai.orchestration.state import ExecutionStatus, OrchestrationResult
from buscai.pricing import CurrencyConverter

_URL_PATTERN = re.compile(r"(?:https?://\S+|www\.\S+|\bebay\.com/\S+)", re.IGNORECASE)
_EBAY_ITEM_ID_PATTERN = re.compile(r"\bv1\|\d+\|\d+\b|\bitem[-_]?\d+\b", re.IGNORECASE)
_CURRENCY_PRICE_PATTERN = re.compile(
    r"(?:US\$|R\$|USD|BRL|EUR|GBP|\$|€|£)\s*\d[\d.,]*|\b\d[\d.,]*\s*(?:USD|BRL|dólares)\b",
    re.IGNORECASE,
)
_ASSISTANT_LISTING_SEGMENT_PATTERN = re.compile(
    r"(?:\bdestaque\s*#\d+|\bprincipais?\s+(?:opções|resultados)\b|\bvendedor\b|\bseller\b|"
    r"\bfeedback\b|\boferta\s*#\d+|\bfrete\b|\bshipping\b|\bitem_id\b|\blink\s*:|"
    r"\banúncio\b|\bproduto\s*#\d+|\b(?:score|pontuação)\s*:)",
    re.IGNORECASE,
)
_LIST_ITEM_PREFIX_PATTERN = re.compile(r"^\s*(?:#\d+|[-*•]|\d+[.)])\s+")
_SENTENCE_SPLIT_PATTERN = re.compile(r"(?<=[\n.!?])\s+")

# Cada resumo cabe no menor CHAT_MAX_MESSAGE_CHARS aceito por Settings (50).
# A chave vem do status da busca ou da ação local, nunca de texto de exibição.
_TURN_SUMMARIES = {
    "clarification_needed": "Foram solicitados mais critérios para a busca.",
    "ok": "Busca concluída com resultados.",
    "all_rejected": "Nenhuma opção atendeu aos critérios obrigatórios.",
    "no_results": "A busca não encontrou candidatos.",
    "comparar_produtos": "Foi solicitada uma comparação.",
    "consultar_ficha_produto": "Foi solicitada uma consulta técnica.",
}
SAFE_ASSISTANT_SUMMARIES = frozenset(_TURN_SUMMARIES.values())


def summarize_chat_turn(status_or_action: str) -> str | None:
    return _TURN_SUMMARIES.get(status_or_action)


def validate_chat_limits(payload: ChatRequest, *, settings: Settings) -> int:
    """Valida limites configuráveis do chat e retorna o limite efetivo de produtos."""
    if len(payload.message) > settings.chat_max_message_chars:
        raise APIError(
            422,
            code="validation_error",
            message=f"message excede o limite configurado ({settings.chat_max_message_chars} caracteres).",
            details=[
                {
                    "field": "body.message",
                    "type": "string_too_long",
                    "message": f"Máximo permitido: {settings.chat_max_message_chars} caracteres.",
                }
            ],
        )

    if len(payload.conversation_history) > settings.chat_max_history_messages:
        raise APIError(
            422,
            code="validation_error",
            message=(
                f"conversation_history excede o máximo configurado ({settings.chat_max_history_messages} mensagens)."
            ),
            details=[
                {
                    "field": "body.conversation_history",
                    "type": "too_long",
                    "message": f"Máximo permitido: {settings.chat_max_history_messages} mensagens.",
                }
            ],
        )

    total_chars = 0
    for idx, turn in enumerate(payload.conversation_history):
        turn_len = len(turn.content)
        total_chars += turn_len
        if turn_len > settings.chat_max_message_chars:
            raise APIError(
                422,
                code="validation_error",
                message=(
                    f"Mensagem histórica #{idx + 1} excede o máximo configurado "
                    f"({settings.chat_max_message_chars} caracteres)."
                ),
                details=[
                    {
                        "field": f"body.conversation_history.{idx}.content",
                        "type": "string_too_long",
                        "message": f"Máximo permitido: {settings.chat_max_message_chars} caracteres.",
                    }
                ],
            )

    if total_chars > settings.chat_max_history_total_chars:
        raise APIError(
            422,
            code="validation_error",
            message=(
                f"conversation_history excede o limite total configurado "
                f"({settings.chat_max_history_total_chars} caracteres)."
            ),
            details=[
                {
                    "field": "body.conversation_history",
                    "type": "too_long",
                    "message": f"Máximo total permitido: {settings.chat_max_history_total_chars} caracteres.",
                }
            ],
        )

    effective_limit = payload.limit if payload.limit is not None else settings.search_default_limit
    if effective_limit > settings.search_max_limit:
        raise APIError(
            422,
            code="validation_error",
            message=f"limit excede o máximo configurado ({settings.search_max_limit}).",
            details=[
                {
                    "field": "body.limit",
                    "type": "less_than_equal",
                    "message": f"Valor máximo permitido: {settings.search_max_limit}.",
                }
            ],
        )
    return effective_limit


def _strip_listing_tokens(text: str) -> str:
    cleaned = _URL_PATTERN.sub(" ", text)
    cleaned = _EBAY_ITEM_ID_PATTERN.sub(" ", cleaned)
    return normalize_chat_text(cleaned)


def _sanitize_assistant_turn(content: str) -> str | None:
    """Remove referências a títulos, URLs, preços, IDs e vendedores de turnos anteriores."""
    segments = [seg.strip() for seg in _SENTENCE_SPLIT_PATTERN.split(content) if seg.strip()]
    safe_segments: list[str] = []
    for seg in segments:
        if (
            _URL_PATTERN.search(seg)
            or _EBAY_ITEM_ID_PATTERN.search(seg)
            or _CURRENCY_PRICE_PATTERN.search(seg)
            or _ASSISTANT_LISTING_SEGMENT_PATTERN.search(seg)
            or _LIST_ITEM_PREFIX_PATTERN.match(seg)
        ):
            continue
        safe_segments.append(seg)

    if not safe_segments:
        return None
    combined = " ".join(safe_segments).strip()
    return combined if combined else None


def sanitize_conversation_history(
    history: Sequence[ChatHistoryMessage],
    current_message: str,
) -> tuple[dict[str, str], ...]:
    """Sanitiza histórico antes de encaminhar ao IntentExtractor sem duplicar a mensagem atual."""
    trimmed_history = list(history)
    normalized_current = normalize_chat_text(current_message).casefold()
    if trimmed_history:
        last_turn = trimmed_history[-1]
        if last_turn.role == "user" and last_turn.content.casefold() == normalized_current:
            trimmed_history.pop()

    sanitized: list[dict[str, str]] = []
    for turn in trimmed_history:
        if turn.role == "user":
            safe_user = _strip_listing_tokens(turn.content)
            if safe_user:
                sanitized.append({"role": "user", "content": safe_user})
        else:
            safe_assistant = _sanitize_assistant_turn(turn.content)
            if safe_assistant:
                sanitized.append({"role": "assistant", "content": safe_assistant})
    return tuple(sanitized)


def _resolve_applied_budget_brl(
    result: OrchestrationResult,
    explicit_budget_brl: Decimal | None,
) -> Decimal | None:
    if explicit_budget_brl is not None:
        return explicit_budget_brl
    if result.intent is not None and result.intent.price.max_price is not None:
        if result.intent.price.currency in (None, "BRL"):
            return Decimal(str(result.intent.price.max_price))
    return None


def _resolve_metadata(
    result: OrchestrationResult,
    search_response: SearchResponseSchema | None,
) -> tuple[str | None, str | None]:
    if search_response is not None:
        return search_response.detected_category, search_response.profile_id
    detected_category = (
        result.search_plan.canonical_category
        if result.search_plan is not None and result.search_plan.canonical_category is not None
        else (result.intent.category if result.intent is not None else None)
    )
    profile_id = (
        result.ranking_result.active_profile_id
        if result.ranking_result is not None and result.ranking_result.active_profile_id is not None
        else (result.validation_result.active_profile_id if result.validation_result is not None else None)
    )
    return detected_category, profile_id


ADVICE_HEADER = "X-BuscaAI-Advice"


class RejectionAdvice(BaseModel):
    """Only aggregate evidence, never rejected listings."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    evaluated: int = Field(ge=0)
    brand_only: int = Field(ge=0)
    over_limit: int = Field(ge=0)
    unknown: int = Field(ge=0)
    item_floor_brl: Decimal | None = Field(default=None, gt=0, max_digits=16, decimal_places=2)
    nearest_brl: Decimal | None = Field(default=None, gt=0, max_digits=16, decimal_places=2)


def rejection_advice(result: OrchestrationResult) -> RejectionAdvice | None:
    validation = result.validation_result
    if not validation:
        return None
    items = validation.all_validations or validation.rejected_candidates
    brand_only = over_limit = unknown = 0
    prices = []
    floors = []
    for item in items:
        blockers = [ev for ev in item.evaluations if ev.priority == "hard" and ev.status == "not_satisfied"]
        unknown += int(item.hard_unknown_count > 0)
        single = item.hard_unknown_count == 0 and item.hard_not_satisfied_count == len(blockers) == 1
        if single and blockers[0].criterion_id == "hard:brand":
            brand_only += 1
        budget = item.budget_evaluation
        if not budget or budget.priority != "hard" or budget.status != "not_satisfied":
            continue
        # Validation can stop as soon as the item alone exceeds the ceiling.
        total = budget.total_price_in_budget_currency
        if total is None:
            total = budget.item_price_in_budget_currency
        if (budget.max_price is None or total is None or total < budget.max_price
                or (budget.max_inclusive and total == budget.max_price)):
            continue
        over_limit += 1
        if (single and blockers[0].criterion_id == "budget"
                and budget.budget_currency == "BRL" and 0 < total < 10**14):
            if budget.shipping_known and budget.total_price_in_budget_currency is not None:
                prices.append(total)
            else:
                floors.append(total)
    return RejectionAdvice(evaluated=len(items), brand_only=brand_only, over_limit=over_limit,
                           unknown=unknown, nearest_brl=min(prices, default=None),
                           item_floor_brl=min(floors, default=None))


def _rejection_details(result: OrchestrationResult) -> str:
    validation = result.validation_result
    if not validation:
        return ""
    labels = {
        "hard:brand": "Marca", "budget": "Orçamento", "hard:condition": "Condição",
        "hard:category": "Categoria", "hard:functional_condition": "Estado de funcionamento",
    }
    totals: dict[str, list[int]] = {}
    for candidate in validation.all_validations or validation.rejected_candidates:
        blockers = [ev for ev in candidate.evaluations
                    if ev.priority == "hard" and ev.status in {"not_satisfied", "unknown"}]
        # Count a listing once per criterion. Never combine different unnamed requirements.
        seen = set()
        for ev in blockers:
            key = ev.criterion_id
            label = labels.get(key)
            if key.startswith("hard:excluded_brand:"):
                label = "Marca excluída"
            elif key.startswith("hard:model:"):
                label = "Modelo"
            elif key.startswith("excluded_feature:"):
                label = "Característica excluída"
            elif key.startswith("hard_feature:"):
                label = "Característica obrigatória"
                feature = key.partition(":")[2]
                if "ram" in feature:
                    label = "Memória RAM"
                elif "ssd" in feature:
                    label = "Armazenamento SSD"
                elif re.fullmatch(r"\d{1,4}\s*hz", feature):
                    label = f"Taxa de atualização de {feature[:-2].strip()} Hz"
                elif feature in {"oled", "ips", "bluetooth", "anc", "4k"}:
                    label = feature.upper()
            if not label or label in seen:
                continue
            seen.add(label)
            counts = totals.setdefault(label, [0, 0, 0])
            counts[int(ev.status == "unknown")] += 1
            if (len(blockers) == 1 and ev.status == "not_satisfied"
                    and candidate.hard_unknown_count == 0 and candidate.hard_not_satisfied_count == 1):
                counts[2] += 1
    details = []
    for label, (failed, unknown, alone) in totals.items():
        if failed:
            details.append(f"{label} fora do pedido em {failed} anúncio{'s' if failed != 1 else ''}.")
        if unknown:
            details.append(f"{label} sem confirmação em {unknown} anúncio{'s' if unknown != 1 else ''}.")
        if alone:
            subject = {"Marca": "a marca", "Orçamento": "o preço", "Memória RAM": "a memória RAM"}.get(label)
            subject = subject or f"o critério “{label}”"
            details.append(f"Em {alone} anúncio{'s' if alone != 1 else ''}, apenas {subject} ficou fora do pedido.")
    return " ".join(details)


def ram_evidence_note(group: RankedProductGroupSchema) -> str:
    best = next((o for o in group.offers if o.is_best_offer_in_group), None)
    if not best:
        return ""
    for ev in best.validation.criteria:
        if not ev.criterion_id.startswith("hard_feature:") or "ram" not in ev.criterion_id:
            continue
        source = {"title": "no título", "short_description": "na descrição"}.get(ev.source_field or "")
        if (ev.source_field or "").startswith("aspects."):
            source = "na ficha técnica"
        if ev.status == "satisfied" and source and ev.evidence:
            return f"A oferta principal informa {ev.evidence} {source}."
        if ev.status == "unknown":
            return "A oferta principal não confirma a memória RAM."
    return ""


def _build_success_message(search_response: SearchResponseSchema) -> str:
    parts: list[str] = []
    cat_part = f" na categoria {search_response.detected_category}" if search_response.detected_category else ""
    profile_part = f" usando o perfil {search_response.profile_id}" if search_response.profile_id else ""
    parts.append(
        f"Encontrei {search_response.total_products} produto(s) "
        f"({search_response.total_offers} oferta(s)){cat_part}{profile_part}."
    )

    rate = search_response.exchange_rate_info
    if rate and rate.source != "bcb_ptax":
        parts.append("Os valores em reais usam uma taxa de referência, sem confirmação da PTAX atual.")
    highlights = search_response.products[:3]
    for group in highlights:
        summary = group.explanation.summary.strip()
        dup_prefix = f"{group.canonical_title} — "
        if summary.startswith(dup_prefix):
            summary = summary[len(dup_prefix) :].strip()
        unknown_note = (
            " (aprovado com informações incompletas no anúncio)"
            if group.approval_state == "approved_with_unknowns"
            else ""
        )
        if note := ram_evidence_note(group):
            summary += " " + note
        parts.append(f"Destaque #{group.rank}: {group.canonical_title} — {summary}{unknown_note}")

    if search_response.relaxed and search_response.relaxations:
        relaxed_fields = ", ".join(step.field for step in search_response.relaxations)
        parts.append(
            f"Preferências flexíveis relaxadas por escassez de resultados ({relaxed_fields}); "
            "requisitos obrigatórios permaneceram preservados."
        )

    if any(not offer.shipping.known for grp in search_response.products for offer in grp.offers):
        parts.append("Aviso: parte dos anúncios não informa frete, não sendo considerado frete grátis.")
    elif any(offer.validation.unknown_criteria for grp in search_response.products for offer in grp.offers):
        parts.append("Aviso: alguns critérios não informados nos anúncios permanecem marcados como desconhecidos.")

    return " ".join(parts)


def build_chat_response(
    result: OrchestrationResult,
    *,
    request_id: str,
    limit: int,
    explicit_budget_brl: Decimal | None = None,
    converter: CurrencyConverter | None = None,
) -> ChatResponse:
    """Constrói resposta conversacional determinística em PT-BR a partir de OrchestrationResult."""
    applied_budget_brl = _resolve_applied_budget_brl(result, explicit_budget_brl)

    if result.status == ExecutionStatus.CLARIFICATION_NEEDED:
        question = (result.clarification_question or "").strip() or (
            "Pode informar qual tipo de produto você procura e suas principais preferências?"
        )
        detected_category, profile_id = _resolve_metadata(result, None)
        return ChatResponse(
            status="clarification_needed",
            request_id=request_id,
            assistant_message=question,
            clarification_needed=True,
            clarification_question=question,
            search_results=None,
            conversation_context=ChatConversationContextSchema(
                detected_category=detected_category,
                profile_id=profile_id,
                applied_budget_brl=applied_budget_brl,
                clarification_needed=True,
                relaxed=False,
                assistant_turn_summary=_TURN_SUMMARIES["clarification_needed"],
            ),
            warnings=[],
        )

    search_response = build_search_response(
        result,
        request_id=request_id,
        limit=limit,
        converter=converter,
    )
    detected_category, profile_id = _resolve_metadata(result, search_response)

    if search_response.status == "ok":
        assistant_message = _build_success_message(search_response)
    elif search_response.status == "all_rejected":
        details = _rejection_details(result)
        assistant_message = (
            f"Analisei {search_response.rejected_count} anúncio{'s' if search_response.rejected_count != 1 else ''}. "
            "Os itens foram rejeitados pelos requisitos obrigatórios "
            "porque não atendiam ao pedido ou faltavam informações. "
            "Os requisitos obrigatórios não são relaxados automaticamente. "
            + (details or "Não consegui identificar qual requisito impediu a seleção.")
        )
    else:
        assistant_message = (
            "Nenhum anúncio foi encontrado na eBay para os critérios informados nesta busca. "
            "Requisitos obrigatórios não foram relaxados. Tente ajustar os termos do produto ou ampliar o escopo."
        )

    return ChatResponse(
        status=search_response.status,
        request_id=request_id,
        assistant_message=assistant_message,
        clarification_needed=False,
        clarification_question=None,
        search_results=search_response,
        conversation_context=ChatConversationContextSchema(
            detected_category=detected_category,
            profile_id=profile_id,
            applied_budget_brl=applied_budget_brl,
            clarification_needed=False,
            relaxed=search_response.relaxed,
            assistant_turn_summary=_TURN_SUMMARIES[search_response.status],
        ),
        warnings=list(search_response.warnings),
    )
