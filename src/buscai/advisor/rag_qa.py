"""RAG Conversacional / Tira-Dúvidas Técnico de Produto com trava estrita contra alucinação (Sprint 5 & 6).

Recupera exclusivamente os fatos estruturados do anúncio (`aspects`, `short_description`,
condição, preço, frete e vendedor) e responde dúvidas técnicas do comprador sem jamais
inventar especificações ausentes.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from collections.abc import Mapping
from decimal import Decimal
from typing import Any

from google import genai
from google.genai import types
from pydantic import BaseModel, ConfigDict, Field

RAG_SYSTEM_PROMPT = """
Você é o consultor técnico honesto do BuscaAI.
Responda à pergunta do comprador sobre o produto selecionado em português claro, amigável e sem jargões internos.

REGRAS OBRIGATÓRIAS DE FIDELIDADE (ANTI-ALUCINAÇÃO):
1. Responda EXCLUSIVAMENTE com base nas informações presentes em CONTEXTO_OFICIAL_DO_ANUNCIO.
2. NUNCA use conhecimento externo sobre o modelo, NUNCA adivinhe e NUNCA invente especificações, portas, slots de upgrade, bateria, voltagem, acessórios inclusos ou garantia.
3. Se o detalhe perguntado NÃO estiver explícito no CONTEXTO_OFICIAL_DO_ANUNCIO, diga claramente que o vendedor não informou esse detalhe específico na ficha do anúncio, cite apenas o que consta relacionado (se houver) e recomende confirmar na página do anúncio antes da compra.
4. Mantenha a resposta curta e direta (2 a 4 frases no máximo).
""".strip()


def _norm(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", " ".join(text.strip().casefold().split()))
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _format_brl(value: Decimal | None) -> str | None:
    if value is None:
        return None
    q = Decimal(str(value)).quantize(Decimal("0.01"))
    txt = f"{q:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {txt}"


class ProductRAGContext(BaseModel):
    """Ficha oficial consolidada em memória para RAG estrito de um único item."""

    model_config = ConfigDict(frozen=True)

    title: str
    brand: str | None = None
    model: str | None = None
    condition: str | None = None
    price_brl_text: str | None = None
    original_price_text: str | None = None
    shipping_text: str
    seller_text: str
    short_description: str | None = None
    aspects: dict[str, tuple[str, ...]] = Field(default_factory=dict)

    def to_prompt_block(self) -> str:
        lines = [f"Produto: {self.title}"]
        if self.brand:
            lines.append(f"Marca: {self.brand}")
        if self.model:
            lines.append(f"Modelo: {self.model}")
        if self.condition:
            lines.append(f"Condição anunciada: {self.condition}")
        if self.price_brl_text:
            orig = f" (original {self.original_price_text})" if self.original_price_text else ""
            lines.append(f"Preço estimado: {self.price_brl_text}{orig}")
        lines.append(f"Frete e entrega: {self.shipping_text}")
        lines.append(f"Vendedor: {self.seller_text}")
        if self.aspects:
            lines.append("Ficha técnica do anúncio:")
            for k, vals in self.aspects.items():
                if vals:
                    lines.append(f"  - {k}: {', '.join(vals)}")
        if self.short_description:
            lines.append(f"Descrição do vendedor: {self.short_description}")
        return "\n".join(lines)

    def combined_corpus_norm(self) -> str:
        parts = [
            self.title,
            self.brand or "",
            self.model or "",
            self.condition or "",
            self.shipping_text,
            self.seller_text,
            self.short_description or "",
        ]
        for k, vals in self.aspects.items():
            parts.append(f"{k} {' '.join(vals)}")
        return _norm(" ".join(p for p in parts if p))


class ProductQAResult(BaseModel):
    """Resposta auditável do Tira-Dúvidas RAG sobre um produto."""

    model_config = ConfigDict(frozen=True)

    product_title: str
    question: str
    answer: str
    grounded_in_evidence: bool
    used_llm: bool = False
    cited_fields: tuple[str, ...] = ()


def build_product_rag_context(
    group_or_offer: Any,
    *,
    enriched_candidate: Any | None = None,
) -> ProductRAGContext:
    """Extrai toda a ficha oficial disponível de um grupo ranqueado ou oferta."""
    offers = getattr(group_or_offer, "offers", None)
    rep = offers[0] if offers else group_or_offer

    title = str(
        getattr(group_or_offer, "canonical_title", None)
        or getattr(rep, "title", None)
        or "Produto selecionado"
    )
    brand = getattr(rep, "brand", None) or (getattr(enriched_candidate, "brand", None) if enriched_candidate else None)
    model = getattr(rep, "model", None) or (getattr(enriched_candidate, "model", None) if enriched_candidate else None)
    condition = getattr(rep, "condition", None)

    price_brl: Decimal | None = None
    sb = getattr(group_or_offer, "score_breakdown", None)
    if sb is not None and getattr(sb, "total_cost_brl", None) is not None:
        price_brl = Decimal(str(sb.total_cost_brl))
    elif getattr(rep, "estimated_price_brl", None) is not None:
        price_brl = Decimal(str(rep.estimated_price_brl.amount))

    raw_price = getattr(rep, "price", None)
    raw_curr = getattr(rep, "currency", None)
    orig_txt = f"{raw_curr} {raw_price}" if raw_price is not None and raw_curr else None

    shipping = getattr(rep, "shipping", None)
    if shipping is not None and getattr(shipping, "known", True):
        if getattr(shipping, "free_shipping", False):
            ship_txt = "Frete grátis"
        elif getattr(shipping, "cost", None) is not None:
            ship_txt = f"Frete de {getattr(shipping, 'currency', 'USD') or 'USD'} {shipping.cost}"
        else:
            ship_txt = "Frete não informado pelo vendedor"
        max_d = getattr(shipping, "estimated_max_days", None)
        min_d = getattr(shipping, "estimated_min_days", None)
        if min_d and max_d:
            ship_txt += f" (prazo estimado de {min_d} a {max_d} dias)"
        elif max_d:
            ship_txt += f" (prazo estimado até {max_d} dias)"
    else:
        ship_txt = "Frete e prazo não informados na ficha do anúncio"

    seller = getattr(rep, "seller", None)
    if seller is not None and getattr(seller, "known", True) and getattr(seller, "feedback_percentage", None) is not None:
        s_name = getattr(seller, "username", None) or "Vendedor verificado"
        s_score = getattr(seller, "feedback_score", None)
        score_part = f", {s_score} avaliações" if s_score is not None else ""
        seller_txt = f"{s_name} ({seller.feedback_percentage}% de aprovação{score_part})"
    else:
        seller_txt = "Reputação do vendedor não detalhada"

    merged_aspects: dict[str, tuple[str, ...]] = {}
    for src in (rep, enriched_candidate):
        if src is None:
            continue
        raw_asp = getattr(src, "aspects", None)
        if isinstance(raw_asp, Mapping):
            for k, vals in raw_asp.items():
                if isinstance(vals, (list, tuple)) and vals:
                    merged_aspects[str(k)] = tuple(str(v) for v in vals if str(v).strip())

    # Inclui evidências explícitas da validação caso o anúncio não tenha localizedAspects carregados
    val = getattr(rep, "validation", None)
    for crit in getattr(val, "criteria", None) or ():
        if getattr(crit, "status", "") == "satisfied" and getattr(crit, "evidence", None):
            label = str(getattr(crit, "criterion_label", "") or "").strip()
            ev = str(crit.evidence).strip()
            if label and ev and label not in merged_aspects and not label.startswith("Categoria:"):
                merged_aspects[label] = (ev,)

    short_desc = (
        getattr(enriched_candidate, "short_description", None)
        if enriched_candidate and getattr(enriched_candidate, "short_description", None)
        else getattr(rep, "short_description", None)
    )

    return ProductRAGContext(
        title=title,
        brand=brand,
        model=model,
        condition=condition,
        price_brl_text=_format_brl(price_brl),
        original_price_text=orig_txt,
        shipping_text=ship_txt,
        seller_text=seller_txt,
        short_description=short_desc,
        aspects=merged_aspects,
    )


_SENSITIVE_SPEC_PROBES: tuple[tuple[str, tuple[str, ...], tuple[str, ...]], ...] = (
    (
        "expansão/upgrade",
        ("upgrade", "expansiv", "expandir", "slot", "m.2", "m2", "soldad", "trocar ssd", "trocar ram"),
        ("upgrade", "expansiv", "slot", "m.2", "soldad", "substituiv", "so-dimm", "sodimm"),
    ),
    (
        "bateria/carregador",
        ("bateria", "removiv", "autonomia", "mah", "wh", "carregador", "fonte"),
        ("bateria", "battery", "wh", "mah", "removiv", "integrada", "carrega"),
    ),
    (
        "portas e conexões",
        ("porta", "portas", "hdmi", "usb", "thunderbolt", "displayport", "p2", "microsd", "ethernet", "rj45"),
        ("ports", "usb", "hdmi", "thunderbolt", "displayport", "sd", "conectividade", "connectivity", "bluetooth"),
    ),
    (
        "garantia e devolução",
        ("garantia", "devolucao", "devolver", "troca", "reembolso"),
        ("warranty", "garantia", "devolucao", "return"),
    ),
    (
        "voltagem",
        ("voltagem", "110v", "220v", "bivolt", "tomada"),
        ("110v", "220v", "bivolt", "voltage", "volt"),
    ),
)


def _check_topic_grounding(question: str, context: ProductRAGContext) -> tuple[bool, str | None]:
    """Verifica se um tópico técnico sensível perguntado realmente consta no contexto."""
    q_norm = _norm(question)
    corpus = context.combined_corpus_norm()
    connectors = r"\b(?:hdmi|usb|thunderbolt|displayport|microsd|ethernet|rj45)\b"
    if set(re.findall(connectors, q_norm)) - set(re.findall(connectors, corpus)):
        return False, "a conexão perguntada"
    for topic_label, question_triggers, evidence_markers in _SENSITIVE_SPEC_PROBES:
        if any(trig in q_norm for trig in question_triggers):
            has_ev = any(ev in corpus for ev in evidence_markers)
            if not has_ev:
                return False, topic_label
    return True, None


def answer_product_question_deterministic(question: str, context: ProductRAGContext) -> ProductQAResult:
    """Motor RAG determinístico e fiel aos dados do anúncio (zero alucinação e zero cota)."""
    q_clean = question.strip()
    q_norm = _norm(q_clean)
    cited: list[str] = []

    is_grounded, missing_topic = _check_topic_grounding(q_clean, context)
    if not is_grounded and missing_topic is not None:
        known_summary = _summarize_known_specs(context)
        extra = f" O que o anúncio confirma é: {known_summary}." if known_summary else ""
        return ProductQAResult(
            product_title=context.title,
            question=q_clean,
            answer=(
                f"O vendedor não informou detalhes sobre {missing_topic} na ficha deste anúncio ({context.title})."
                f"{extra} Recomendo confirmar esse ponto direto no anúncio antes de fechar a compra."
            ),
            grounded_in_evidence=False,
            used_llm=False,
            cited_fields=tuple(context.aspects.keys())[:3],
        )

    # 1. Perguntas sobre upgrade / expansão / slots
    if any(k in q_norm for k in ("upgrade", "expansiv", "expandir", "slot", "m.2", "m2", "soldad")):
        matches = _find_matching_facts(context, ("upgrade", "slot", "m.2", "soldad", "substituiv", "so-dimm", "ram", "ssd"))
        if matches:
            cited.extend(k for k, _ in matches)
            details = "; ".join(f"{v}" for _, v in matches[:3])
            return ProductQAResult(
                product_title=context.title,
                question=q_clean,
                answer=f"Segundo a ficha oficial do anúncio: {details}.",
                grounded_in_evidence=True,
                used_llm=False,
                cited_fields=tuple(dict.fromkeys(cited)),
            )

    # 2. Perguntas sobre bateria
    if any(k in q_norm for k in ("bateria", "removiv", "autonomia", "carregador")):
        matches = _find_matching_facts(context, ("battery", "bateria", "wh", "mah", "removiv", "recarga"))
        if matches:
            cited.extend(k for k, _ in matches)
            details = "; ".join(v for _, v in matches[:2])
            return ProductQAResult(
                product_title=context.title,
                question=q_clean,
                answer=f"De acordo com as informações do anúncio: {details}.",
                grounded_in_evidence=True,
                used_llm=False,
                cited_fields=tuple(dict.fromkeys(cited)),
            )

    # 3. Perguntas sobre frete, prazo ou entrega
    if any(k in q_norm for k in ("frete", "entrega", "prazo", "demora", "envio", "chega")):
        return ProductQAResult(
            product_title=context.title,
            question=q_clean,
            answer=(
                f"Sobre o envio de {context.title}: {context.shipping_text}. "
                "Lembrando que os valores em R$ são uma referência cambial sem eventuais taxas de importação."
            ),
            grounded_in_evidence=True,
            used_llm=False,
            cited_fields=("shipping",),
        )

    # 4. Perguntas sobre vendedor, confiança, condição ou garantia
    if any(k in q_norm for k in ("vendedor", "confiav", "reputacao", "avaliacao", "novo", "usado", "estado", "garantia", "devolucao")):
        warr = _find_matching_facts(context, ("warranty", "garantia", "devolucao", "return"))
        warr_txt = f" Garantia/devolução informada: {warr[0][1]}." if warr else ""
        cond_txt = f" Estado anunciado: {context.condition}." if context.condition else ""
        return ProductQAResult(
            product_title=context.title,
            question=q_clean,
            answer=f"Vendedor: {context.seller_text}.{cond_txt}{warr_txt}",
            grounded_in_evidence=True,
            used_llm=False,
            cited_fields=("seller", "condition"),
        )

    # 5. Perguntas sobre preço / valor
    if any(k in q_norm for k in ("preco", "valor", "custa", "orcamento", "dolar")):
        price_info = context.price_brl_text or context.original_price_text or "não informado"
        orig = f" (anunciado por {context.original_price_text})" if context.original_price_text else ""
        return ProductQAResult(
            product_title=context.title,
            question=q_clean,
            answer=f"O valor estimado desta oferta é {price_info}{orig}, com {context.shipping_text.lower()}.",
            grounded_in_evidence=True,
            used_llm=False,
            cited_fields=("price", "shipping"),
        )

    # 6. Busca por palavras-chave da pergunta nos atributos e descrição oficial
    q_tokens = [
        tok
        for tok in re.findall(r"[a-z0-9]{3,}", q_norm)
        if tok not in {"esse", "esta", "este", "produto", "item", "notebook", "celular", "monitor", "fone", "tem", "qual", "como", "para", "permite", "possui", "vem", "com"}
    ]
    if q_tokens:
        matches = _find_matching_facts(context, tuple(q_tokens))
        if matches:
            cited.extend(k for k, _ in matches)
            details = "; ".join(f"{k}: {v}" if k != "Descrição" else v for k, v in matches[:3])
            return ProductQAResult(
                product_title=context.title,
                question=q_clean,
                answer=f"Encontrei na ficha do anúncio ({context.title}): {details}.",
                grounded_in_evidence=True,
                used_llm=False,
                cited_fields=tuple(dict.fromkeys(cited)),
            )

    known = _summarize_known_specs(context)
    if known and any(k in q_norm for k in ("ficha", "especificac", "detalhe", "configurac", "resumo", "tudo")):
        return ProductQAResult(
            product_title=context.title,
            question=q_clean,
            answer=f"Aqui está o resumo oficial do anúncio: {known}. ({context.shipping_text}; {context.seller_text}).",
            grounded_in_evidence=True,
            used_llm=False,
            cited_fields=tuple(context.aspects.keys())[:4],
        )

    extra_known = f" Na ficha constam apenas: {known}." if known else ""
    return ProductQAResult(
        product_title=context.title,
        question=q_clean,
        answer=(
            f"Esse detalhe específico não consta nas especificações informadas pelo vendedor para {context.title}."
            f"{extra_known} Vale conferir diretamente na página do anúncio antes de comprar."
        ),
        grounded_in_evidence=False,
        used_llm=False,
        cited_fields=(),
    )


def _find_matching_facts(
    context: ProductRAGContext,
    keywords: tuple[str, ...],
) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for k, vals in context.aspects.items():
        joined = ", ".join(vals)
        hay = _norm(f"{k} {joined}")
        if any(kw in hay for kw in keywords):
            found.append((k, joined))
    if context.short_description:
        desc_norm = _norm(context.short_description)
        if any(kw in desc_norm for kw in keywords):
            found.append(("Descrição", context.short_description))
    if not found:
        title_norm = _norm(context.title)
        if any(kw in title_norm for kw in keywords):
            found.append(("Título do anúncio", context.title))
    return found


def _summarize_known_specs(context: ProductRAGContext) -> str:
    items: list[str] = []
    for k, vals in list(context.aspects.items())[:5]:
        if vals:
            items.append(f"{k}: {', '.join(vals)}")
    return "; ".join(items)


def answer_product_question(
    question: str,
    group_or_offer: Any,
    *,
    enriched_candidate: Any | None = None,
    gemini_api_key: str | None = None,
    gemini_model: str = "gemini-2.5-flash",
    genai_client: Any | None = None,
) -> ProductQAResult:
    """Responde dúvida técnica sobre um item via Gemini RAG ancorado (ou fallback determinístico)."""
    context = build_product_rag_context(group_or_offer, enriched_candidate=enriched_candidate)
    is_grounded, missing_topic = _check_topic_grounding(question, context)

    # Trava pré-LLM (Sprint 6): se o tópico sensível não existe de todo na ficha, nunca arrisca alucinação
    if not is_grounded and missing_topic is not None:
        return answer_product_question_deterministic(question, context)

    active_client = genai_client
    if active_client is None and gemini_api_key:
        active_client = genai.Client(api_key=gemini_api_key)

    if active_client is not None:
        prompt = (
            f"CONTEXTO_OFICIAL_DO_ANUNCIO:\n{context.to_prompt_block()}\n\n"
            f"PERGUNTA_DO_COMPRADOR:\n{question.strip()}"
        )
        try:
            resp = active_client.models.generate_content(
                model=gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=RAG_SYSTEM_PROMPT,
                    temperature=0.0,
                    max_output_tokens=260,
                ),
            )
            llm_text = (getattr(resp, "text", None) or "").strip()
            if llm_text:
                return ProductQAResult(
                    product_title=context.title,
                    question=question.strip(),
                    answer=llm_text,
                    grounded_in_evidence=is_grounded,
                    used_llm=True,
                    cited_fields=tuple(context.aspects.keys())[:4],
                )
        except Exception as exc:
            logging.getLogger("buscai.rag").warning("rag_llm_fallback: %s", type(exc).__name__)

    return answer_product_question_deterministic(question, context)
