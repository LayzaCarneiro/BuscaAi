"""Agente Orquestrador com Function Calling (Tool Use), Comparador e Explicador LLM (Sprints 4 & 5).

Expõe ferramentas reais invocáveis pelo Gemini (`tools=[...]`):
- `buscar_catalogo`: aciona busca semântica + validação + reranking multicritério;
- `comparar_produtos`: compara lado a lado dois produtos recomendados na sessão;
- `consultar_ficha_produto`: aciona o RAG técnico anti-alucinação sobre um item específico.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from collections.abc import Sequence
from decimal import Decimal
from typing import Any, Literal

from google import genai
from google.genai import types
from pydantic import BaseModel, ConfigDict

from buscai.advisor.rag_qa import build_product_rag_context

ORCHESTRATOR_TOOL_PROMPT = """
Você é o Agente Orquestrador de Compras do BuscaAI.
Analise a mensagem atual do comprador e os produtos já recomendados na sessão (se houver) e decida qual ferramenta chamar:

1. Se o comprador pedir para COMPARAR dois produtos já listados (ex.: "compare o #1 e o #2", "qual a diferença entre o Lenovo e o Dell?", "qual vale mais a pena entre os dois primeiros?"), chame `comparar_produtos`.
2. Se já houver produtos listados e o comprador fizer uma PERGUNTA TÉCNICA ou DÚVIDA ESPECÍFICA sobre um deles (ex.: "esse primeiro permite upgrade de SSD?", "a bateria do Lenovo é removível?", "qual o prazo de entrega do #2?", "o vendedor é confiável?"), chame `consultar_ficha_produto`.
3. Se o pedido for VAGO demais sem nenhum tipo de produto identificável (ex.: "quero um presente pro meu pai", "me indica algo legal"), NÃO chame ferramentas: responda direto com 1 pergunta curta e amigável pedindo o tipo de produto ou gosto da pessoa e a faixa de valor em R$.
4. Em todos os demais casos de busca de produto ou refinamento de critérios (ex.: mudar orçamento, marca, condição ou pedir outro produto), chame `buscar_catalogo`.
""".strip()

EXPLAINER_SYSTEM_PROMPT = """
Você é o Explicador Transparente do BuscaAI.
Receba o pedido do comprador e os FATORES OBJETIVOS DE RANQUEAMENTO dos produtos aprovados.
Escreva um parecer curto (2 frases em português natural, amigável e sem jargões técnicos) explicando por que o #1 ficou no topo e apontando honestamente a diferença para a alternativa seguinte (se houver).
REGRA ESTRITA: cite APENAS números, preços e características presentes nos FATORES OBJETIVOS fornecidos. Nunca invente especificações.
""".strip()


def _norm(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", " ".join(text.strip().casefold().split()))
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _group_price_brl(group: Any) -> Decimal | None:
    sb = getattr(group, "score_breakdown", None)
    if sb is not None and getattr(sb, "total_cost_brl", None) is not None:
        return Decimal(str(sb.total_cost_brl))
    offers = getattr(group, "offers", None) or []
    if offers and getattr(offers[0], "estimated_price_brl", None) is not None:
        return Decimal(str(offers[0].estimated_price_brl.amount))
    return None


def _fmt_brl(val: Decimal | None) -> str:
    if val is None:
        return "valor não informado"
    q = Decimal(str(val)).quantize(Decimal("0.01"))
    txt = f"{q:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {txt}"


class ToolRoutingDecision(BaseModel):
    """Decisão estruturada tomada pelo Agente Orquestrador (Function Calling ou Determinístico)."""

    model_config = ConfigDict(frozen=True)

    action: Literal["buscar_catalogo", "comparar_produtos", "consultar_ficha_produto", "clarify"]
    search_query: str | None = None
    ref_a: str | None = None
    ref_b: str | None = None
    question: str | None = None
    clarification_text: str | None = None
    used_llm_tool_call: bool = False


def resolve_product_reference(ref: str | None, groups: Sequence[Any]) -> Any | None:
    """Localiza um produto na lista atual por posição (#1, primeiro) ou nome/marca/modelo."""
    if not groups:
        return None
    if not ref or not ref.strip():
        return groups[0]

    r_norm = _norm(ref)
    num_match = re.search(r"#?\b([1-9]\d?)\b", r_norm)
    if num_match:
        idx = int(num_match.group(1)) - 1
        if 0 <= idx < len(groups):
            return groups[idx]

    ordinals = {
        "primeir": 0,
        "top 1": 0,
        "lider": 0,
        "segund": 1,
        "terceir": 2,
        "quart": 3,
        "quint": 4,
        "ultim": len(groups) - 1,
    }
    for prefix, pos in ordinals.items():
        if prefix in r_norm and 0 <= pos < len(groups):
            return groups[pos]

    best_group = None
    best_hits = 0
    tokens = [t for t in re.findall(r"[a-z0-9]{2,}", r_norm) if t not in {"item", "opcao", "produto", "modelo"}]
    for grp in groups:
        title_norm = _norm(str(getattr(grp, "canonical_title", "")))
        hits = sum(1 for tok in tokens if tok in title_norm)
        if hits > best_hits:
            best_hits = hits
            best_group = grp
    return best_group


def compare_product_groups(group_a: Any, group_b: Any) -> str:
    """Compara lado a lado dois produtos ranqueados usando apenas dados verificados."""
    ctx_a = build_product_rag_context(group_a)
    ctx_b = build_product_rag_context(group_b)

    price_a = _group_price_brl(group_a)
    price_b = _group_price_brl(group_b)
    score_a = int(round(float(group_a.score_breakdown.final_score) * 100))
    score_b = int(round(float(group_b.score_breakdown.final_score) * 100))

    specs_a = ", ".join(f"{k}: {', '.join(v)}" for k, v in list(ctx_a.aspects.items())[:3] if v) or "ficha básica"
    specs_b = ", ".join(f"{k}: {', '.join(v)}" for k, v in list(ctx_b.aspects.items())[:3] if v) or "ficha básica"

    diff_line = ""
    if price_a is not None and price_b is not None:
        diff = abs(price_a - price_b)
        if diff == 0:
            diff_line = "Os dois saem pelo mesmo valor estimado."
        else:
            cheaper_title = ctx_a.title if price_a < price_b else ctx_b.title
            diff_line = f"Diferença de preço: {cheaper_title} custa {_fmt_brl(diff)} a menos."

    better_title = ctx_a.title if score_a >= score_b else ctx_b.title
    verdict = (
        f"Resumo: {better_title} leva vantagem na avaliação geral ({max(score_a, score_b)}/100 contra {min(score_a, score_b)}/100)."
    )
    if diff_line:
        verdict = f"{verdict} {diff_line}"

    return (
        f"Comparativo direto:\n"
        f"• Opção A — {ctx_a.title}: {_fmt_brl(price_a)} | Nota {score_a}/100 | {ctx_a.shipping_text} | {specs_a}.\n"
        f"• Opção B — {ctx_b.title}: {_fmt_brl(price_b)} | Nota {score_b}/100 | {ctx_b.shipping_text} | {specs_b}.\n"
        f"• {verdict}"
    )


def _build_gemini_tool_declarations() -> types.Tool:
    return types.Tool(
        function_declarations=[
            types.FunctionDeclaration(
                name="buscar_catalogo",
                description="Busca ou refina produtos no catálogo a partir da necessidade do comprador.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "consulta_usuario": types.Schema(
                            type=types.Type.STRING,
                            description="Pedido completo ou refinamento em português.",
                        ),
                    },
                    required=["consulta_usuario"],
                ),
            ),
            types.FunctionDeclaration(
                name="comparar_produtos",
                description="Compara lado a lado dois produtos já recomendados na sessão atual.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "referencia_a": types.Schema(
                            type=types.Type.STRING,
                            description="Posição (#1, #2) ou nome/marca do primeiro produto.",
                        ),
                        "referencia_b": types.Schema(
                            type=types.Type.STRING,
                            description="Posição (#1, #2) ou nome/marca do segundo produto.",
                        ),
                    },
                    required=["referencia_a", "referencia_b"],
                ),
            ),
            types.FunctionDeclaration(
                name="consultar_ficha_produto",
                description="Responde dúvida técnica, de compatibilidade, upgrade, bateria, garantia ou frete sobre um produto listado.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "referencia_produto": types.Schema(
                            type=types.Type.STRING,
                            description="Posição (#1, primeiro) ou nome/marca do produto listado.",
                        ),
                        "pergunta_tecnica": types.Schema(
                            type=types.Type.STRING,
                            description="Pergunta do comprador sobre o produto.",
                        ),
                    },
                    required=["referencia_produto", "pergunta_tecnica"],
                ),
            ),
        ]
    )


_COMPARE_RE = re.compile(
    r"\b(?:compar\w*|diferen[çc]a\s+entre|qual\s+(?:dos\s+dois|deles)\s+vale|versus|\bvs\.?\b)\b",
    re.IGNORECASE,
)
_ITEM_QA_RE = re.compile(
    r"(?:\b(?:esse|este|essa|esta|o\s+primeiro|a\s+primeira|o\s+segundo|a\s+segunda|op[çc][aã]o\s*[1-9]|#[1-9])\b.*"
    r"\b(?:permite|aceita|tem|possui|vem\s+com|suporta|bateria|upgrade|ssd|slot|garantia|devolu[çc][aã]o|frete|prazo|remov[ií]vel|processador|porta|portas|voltagem)\b|"
    r"\b(?:permite\s+upgrade|bateria\s+[eé]\s+remov[ií]vel|qual\s+o\s+prazo\s+de\s+entrega|tem\s+slot\s+m\.?2)\b)",
    re.IGNORECASE,
)
_VAGUE_GIFT_RE = re.compile(
    r"^\s*(?:quero|procuro|preciso\s+de|me\s+indica|sugira)?\s*(?:um\s+)?(?:presente|algo\s+legal|alguma\s+coisa|uma\s+dica)(?:\s+(?:para|pro|pra|p/)\s+[\w\s]+)?\s*[?!.]*\s*$",
    re.IGNORECASE,
)


def route_turn_deterministic(message: str, active_groups: Sequence[Any]) -> ToolRoutingDecision:
    """Roteador determinístico de ferramentas (0 consumo de cota; espelho fiel do Function Calling)."""
    clean = message.strip()
    norm_msg = _norm(clean)

    if _VAGUE_GIFT_RE.match(clean):
        return ToolRoutingDecision(
            action="clarify",
            clarification_text=(
                "Claro! Para acertar na sugestão, que tipo de produto a pessoa curte "
                "(ex.: eletrônicos, livros, games, casa, esportes) e até quanto você pretende gastar em R$?"
            ),
            used_llm_tool_call=False,
        )

    if active_groups and _COMPARE_RE.search(clean):
        if len(active_groups) == 1:
            return ToolRoutingDecision(
                action="comparar_produtos",
                ref_a="#1",
                ref_b="#1",
                used_llm_tool_call=False,
            )
        nums = re.findall(r"#?\b([1-9])\b", norm_msg)
        if len(nums) >= 2:
            return ToolRoutingDecision(
                action="comparar_produtos",
                ref_a=f"#{nums[0]}",
                ref_b=f"#{nums[1]}",
                used_llm_tool_call=False,
            )
        # Tenta localizar marcas/títulos mencionados (incluindo repetição da mesma marca, ex.: "Lenovo com Lenovo")
        matched_indices: list[int] = []
        repeated_same_idx: int | None = None
        for idx, grp in enumerate(active_groups):
            t_norm = _norm(str(getattr(grp, "canonical_title", "")))
            brand_tok = t_norm.split()[0] if t_norm else ""
            if brand_tok and len(brand_tok) >= 2 and brand_tok in norm_msg:
                if len(re.findall(rf"\b{re.escape(brand_tok)}\b", norm_msg)) >= 2:
                    repeated_same_idx = idx
                if idx not in matched_indices:
                    matched_indices.append(idx)
        if len(matched_indices) >= 2:
            return ToolRoutingDecision(
                action="comparar_produtos",
                ref_a=f"#{matched_indices[0] + 1}",
                ref_b=f"#{matched_indices[1] + 1}",
                used_llm_tool_call=False,
            )
        if repeated_same_idx is not None and len(matched_indices) == 1:
            return ToolRoutingDecision(
                action="comparar_produtos",
                ref_a=f"#{repeated_same_idx + 1}",
                ref_b=f"#{repeated_same_idx + 1}",
                used_llm_tool_call=False,
            )
        return ToolRoutingDecision(
            action="comparar_produtos",
            ref_a="#1",
            ref_b="#2",
            used_llm_tool_call=False,
        )

    if active_groups and _ITEM_QA_RE.search(clean):
        target_ref = "#1"
        num_match = re.search(r"(?:op[çc][aã]o\s*|#)([1-9])\b", norm_msg)
        if num_match:
            target_ref = f"#{num_match.group(1)}"
        elif "segund" in norm_msg and len(active_groups) >= 2:
            target_ref = "#2"
        elif "terceir" in norm_msg and len(active_groups) >= 3:
            target_ref = "#3"
        else:
            for idx, grp in enumerate(active_groups):
                t_norm = _norm(str(getattr(grp, "canonical_title", "")))
                brand_tok = t_norm.split()[0] if t_norm else ""
                if brand_tok and len(brand_tok) >= 3 and brand_tok in norm_msg:
                    target_ref = f"#{idx + 1}"
                    break
        return ToolRoutingDecision(
            action="consultar_ficha_produto",
            ref_a=target_ref,
            question=clean,
            used_llm_tool_call=False,
        )

    return ToolRoutingDecision(
        action="buscar_catalogo",
        search_query=clean,
        used_llm_tool_call=False,
    )


def route_turn_with_function_calling(
    message: str,
    active_groups: Sequence[Any],
    *,
    gemini_api_key: str | None = None,
    gemini_model: str = "gemini-2.5-flash",
    genai_client: Any | None = None,
) -> ToolRoutingDecision:
    """Executa Function Calling real no Gemini quando há sessão ativa (com fallback determinístico)."""
    det = route_turn_deterministic(message, active_groups)

    # Economia inteligente de cota: só aciona a chamada de roteamento por Tool Use no LLM quando já há
    # produtos recomendados na sessão (onde coexistem comparar_produtos, consultar_ficha_produto e buscar_catalogo)
    # ou quando um cliente injetado de teste estiver presente.
    active_client = genai_client
    if active_client is None and gemini_api_key and active_groups:
        active_client = genai.Client(api_key=gemini_api_key)

    if active_client is None:
        return det

    items_summary = "\n".join(
        f"#{idx + 1}: {getattr(g, 'canonical_title', 'Produto')}"
        for idx, g in enumerate(active_groups[:5])
    )
    context_block = (
        f"PRODUTOS ATIVOS NA TELA:\n{items_summary}\n\n" if items_summary else "NENHUM PRODUTO ATIVO NA SESSÃO.\n\n"
    )
    prompt = f"{context_block}MENSAGEM DO COMPRADOR: {message.strip()}"

    try:
        resp = active_client.models.generate_content(
            model=gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=ORCHESTRATOR_TOOL_PROMPT,
                tools=[_build_gemini_tool_declarations()],
                temperature=0.0,
                max_output_tokens=200,
            ),
        )
        fn_calls = getattr(resp, "function_calls", None)
        if fn_calls:
            call = fn_calls[0]
            fn_name = getattr(call, "name", "")
            args = dict(getattr(call, "args", None) or {})
            if fn_name == "comparar_produtos" and len(active_groups) >= 2:
                return ToolRoutingDecision(
                    action="comparar_produtos",
                    ref_a=str(args.get("referencia_a") or "#1"),
                    ref_b=str(args.get("referencia_b") or "#2"),
                    used_llm_tool_call=True,
                )
            if fn_name == "consultar_ficha_produto" and active_groups:
                return ToolRoutingDecision(
                    action="consultar_ficha_produto",
                    ref_a=str(args.get("referencia_produto") or "#1"),
                    question=str(args.get("pergunta_tecnica") or message.strip()),
                    used_llm_tool_call=True,
                )
            if fn_name == "buscar_catalogo":
                return ToolRoutingDecision(
                    action="buscar_catalogo",
                    search_query=str(args.get("consulta_usuario") or message.strip()),
                    used_llm_tool_call=True,
                )
        direct_text = (getattr(resp, "text", None) or "").strip()
        if direct_text and not active_groups:
            return ToolRoutingDecision(
                action="clarify",
                clarification_text=direct_text,
                used_llm_tool_call=True,
            )
    except Exception as exc:
        logging.getLogger("buscai.agent").warning("tool_router_fallback: %s", type(exc).__name__)

    return det


def generate_grounded_ranking_summary(
    user_query: str,
    groups: Sequence[Any],
    *,
    gemini_api_key: str | None = None,
    gemini_model: str = "gemini-2.5-flash",
    genai_client: Any | None = None,
) -> str | None:
    """Gera parecer em linguagem natural via LLM ancorado estritamente nos fatores objetivos do ranking."""
    if not groups:
        return None

    active_client = genai_client
    if active_client is None and gemini_api_key:
        active_client = genai.Client(api_key=gemini_api_key)
    if active_client is None:
        return None

    fact_lines: list[str] = []
    for idx, grp in enumerate(groups[:3]):
        ctx = build_product_rag_context(grp)
        score_pct = int(round(float(grp.score_breakdown.final_score) * 100))
        specs = ", ".join(f"{k}: {', '.join(v)}" for k, v in list(ctx.aspects.items())[:3] if v)
        fact_lines.append(
            f"#{idx + 1} {ctx.title} | Preço: {ctx.price_brl_text or ctx.original_price_text} | "
            f"Nota: {score_pct}/100 | {ctx.shipping_text} | {ctx.seller_text}"
            + (f" | Ficha: {specs}" if specs else "")
        )

    prompt = (
        f"PEDIDO DO COMPRADOR: {user_query.strip()}\n\n"
        f"FATORES OBJETIVOS DE RANQUEAMENTO:\n" + "\n".join(fact_lines)
    )
    try:
        resp = active_client.models.generate_content(
            model=gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=EXPLAINER_SYSTEM_PROMPT,
                temperature=0.0,
                max_output_tokens=180,
            ),
        )
        text = (getattr(resp, "text", None) or "").strip()
        return text or None
    except Exception as exc:
        logging.getLogger("buscai.explainer").warning("llm_explainer_fallback: %s", type(exc).__name__)
        return None
