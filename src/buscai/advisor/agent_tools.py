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
from userintent.chat_criteria import brand_mentions, read_criteria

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


def _includes_shipping(group: Any) -> bool:
    score = getattr(group, "score_breakdown", None)
    return bool(getattr(score, "shipping_known", False) and getattr(score, "total_cost_brl", None) is not None)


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
    local_answer: str | None = None
    used_llm_tool_call: bool = False


def resolve_product_reference(ref: str | None, groups: Sequence[Any]) -> Any | None:
    """Localiza um produto na lista atual por posição (#1, primeiro) ou nome/marca/modelo."""
    if not groups:
        return None
    if not ref or not ref.strip():
        return groups[0] if len(groups) == 1 else None

    r_norm = _norm(ref)
    num_match = re.fullmatch(r"(?:item |opcao |produto )?#?(\d+)", r_norm)
    if num_match:
        idx = int(num_match.group(1)) - 1
        return groups[idx] if 0 <= idx < len(groups) else None
    if ordinal := re.fullmatch(r"(?:o |a )?(primeir|segund|terceir|quart|quint|ultim)[oa]", r_norm):
        idx = _ORDINAL.get(ordinal[1], len(groups)) - 1
        return groups[idx] if idx < len(groups) else None

    tokens = set(re.findall(r"[a-z0-9]+", r_norm)) - {"o", "a", "item", "opcao", "produto", "modelo"}
    matches = [
        group for group in groups if tokens and tokens <= set(re.findall(
            r"[a-z0-9]+", _norm(str(getattr(group, "canonical_title", "")))
        ))
    ]
    return matches[0] if len(matches) == 1 else None


_POSITION = re.compile(
    r"#\s*(\d+)|\b(?:item|produto|opcao|top)\s+(\d+)\b|"
    r"\b(primeir[oa]|segund[oa]|terceir[oa]|quart[oa]|quint[oa]|ultim[oa])\b"
)
_ORDINAL = {"primeir": 1, "segund": 2, "terceir": 3, "quart": 4, "quint": 5}


def _references(message: str, groups: Sequence[Any]) -> list[str]:
    positions = list(_POSITION.finditer(message))
    refs = {m.start(): f"#{m[1] or m[2] or _ORDINAL.get(m[3][:-1], len(groups))}" for m in positions}
    titles = {_norm(str(getattr(group, "canonical_title", ""))) for group in groups} - {""}
    names = {title.split()[0] for title in titles if len(title.split()[0]) >= 2}
    brands = brand_mentions(message) if groups else ()
    matches = sorted({*titles, *names, *brands}, key=lambda name: (-len(name), name))
    if matches:
        pattern = r"\b(?:" + "|".join(map(re.escape, matches)) + r")\b"
        for name in re.finditer(pattern, message):
            adjacent = next((
                m for m in positions if m.end() <= name.start()
                and re.fullmatch(r"\s*(?:(?:da|do|de)\s+)?", message[m.end():name.start()])
            ), None)
            if adjacent is None:
                refs[name.start()] = name.group()
                continue
            target = resolve_product_reference(refs[adjacent.start()], groups)
            title = _norm(str(getattr(target, "canonical_title", "")))
            if not re.search(r"\b" + re.escape(name.group()) + r"\b", title):
                refs[adjacent.start()] = "#0"
    return [ref for _, ref in sorted(refs.items())]


def answer_lightest_product(question: str, groups: Sequence[Any]) -> str | None:
    refs = _references(_norm(question), groups)
    if refs:
        targets = [resolve_product_reference(ref, groups) for ref in refs]
        if any(target is None for target in targets) or len({id(target) for target in targets}) < 2:
            return None
        groups = targets
    elif "dos dois" in _norm(question) and len(groups) != 2:
        return None
    weights: list[tuple[Decimal, str, str]] = []
    for group in groups:
        context = build_product_rag_context(group)
        values = {
            (Decimal(match[1].replace(",", ".")) * (1000 if match[2] == "kg" else 1), match[0])
            for key, aspects in context.aspects.items() if _norm(key) in {"weight", "item weight", "peso", "peso do produto"}
            for aspect in aspects if (match := re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*(kg|g)\s*", _norm(aspect)))
        }
        if len(values) != 1:
            return None
        grams, original = values.pop()
        weights.append((grams, context.title, original.strip()))
    if len(weights) < 2:
        return None
    lightest = min(weight for weight, _, _ in weights)
    tied = [f"{title} ({original})" for weight, title, original in weights if weight == lightest]
    return "Menor peso informado na ficha: " + ", ".join(tied) + "."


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
    if price_a is None or price_b is None:
        diff_line = "Faltam preços em reais para comparar os totais."
    elif _includes_shipping(group_a) != _includes_shipping(group_b):
        diff_line = "Só uma opção inclui frete no valor informado. Não dá para comparar os totais."
    else:
        diff = abs(price_a - price_b)
        basis = "com frete" if _includes_shipping(group_a) else "sem contar o frete"
        if diff == 0:
            diff_line = f"Os dois saem pelo mesmo valor estimado {basis}."
        else:
            cheaper_title = ctx_a.title if price_a < price_b else ctx_b.title
            diff_line = f"Diferença de preço: {cheaper_title} custa {_fmt_brl(diff)} a menos {basis}."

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


def _visible_recommendation(message: str, groups: Sequence[Any]) -> ToolRoutingDecision | None:
    """Answer only unambiguous follow-ups about the currently visible list."""
    price = re.fullmatch(
        r"(?:tem (?:algum|um|alguma|uma)|qual (?:desses |deles )?(?:e )?[oa]) mais barat[oa]", message
    )
    # Resolve the comparison target, purpose and request separately, so word
    # order can vary without diverting a new search or a constraint update.
    words = set(re.findall(r"\w+", message))
    programming = (
        bool(words & {"programacao", "programar", "codar", "desenvolver"})
        and bool(words & {"desses", "deles", "destes", "dessas", "esses", "essas", "dois"})
        and bool(words & {"melhor", "vale", "recomenda", "indicaria", "escolheria", "recomendaria", "indica"})
        and not words.intersection({"busque", "procure", "refaca", "pesquise", "exceto", "nao", "sem"})
        and not re.search(r"\d|#|r\$", message)
        and not re.search(r"\b(?:primeir[oa]|segund[oa]|terceir[oa]|ultim[oa])\b", message)
        and all(item.key == "use" for item in read_criteria(message))
    )
    if not (price or programming):
        return None
    if len(groups) < 2 or ("dos dois" in message and len(groups) != 2):
        return ToolRoutingDecision(action="clarify", clarification_text="Quais opções você quer comparar?")
    costs = [(cost, i) for i, group in enumerate(groups, 1) if (cost := _group_price_brl(group)) is not None]
    shipping = {_includes_shipping(groups[i - 1]) for _, i in costs}
    basis = "com frete" if shipping == {True} else "sem contar o frete"
    if price:
        if len(costs) < 2:
            text = "Não há dois valores em reais disponíveis para comparar."
        elif len(shipping) > 1:
            text = "Só alguns preços incluem frete. Ainda não dá para saber qual opção sai mais barata."
        else:
            minimum = min(costs)[0]
            positions = ", ".join(f"#{i}" for cost, i in costs if cost == minimum)
            text = f"Menor valor estimado {basis} entre as opções com preço em reais: {positions} ({_fmt_brl(minimum)})."
    else:
        lines = []
        memory = {}
        for i, group in enumerate(groups, 1):
            offers = getattr(group, "offers", ())
            if not offers:
                continue
            offer = next((o for o in offers if getattr(o, "is_best_offer_in_group", False)), offers[0])
            aspects = getattr(offer, "aspects", None) or {}
            specs = [
                f"{key}: {', '.join(values)}" for key, values in aspects.items()
                if _norm(key) in {"ram", "ram size", "memoria ram", "processor", "processador", "cpu", "ssd capacity"}
                and values
            ]
            if specs:
                lines.append(f"#{i} — " + ", ".join(specs))
            ram = [v for k, values in aspects.items() if _norm(k) in {"ram", "ram size", "memoria ram"} for v in values]
            validated = [e for e in getattr(getattr(offer, "validation", None), "criteria", ())
                         if e.criterion_id.startswith("hard_feature:") and "ram" in e.criterion_id]
            if validated:
                confirmed = {e.evidence for e in validated if e.status == "satisfied" and e.source_field}
                if len(confirmed) == 1 and all(e.status == "satisfied" for e in validated):
                    evidence = confirmed.pop() or ""
                    if matched := re.fullmatch(r"(\d+)\s*GB RAM", evidence, re.I):
                        memory[i] = int(matched[1])
                        if not ram:
                            lines.append(f"#{i} — {evidence}")
            elif len(ram) == 1 and (amount := re.fullmatch(r"([1-9]\d{0,3})\s*gb", _norm(ram[0]))):
                memory[i] = int(amount[1])
        text = "Para programação, compare memória RAM e processador. "
        if len(memory) == len(groups) and list(memory.values()).count(max(memory.values())) == 1:
            best = max(memory, key=memory.__getitem__)
            text += (
                f"Para usar várias ferramentas ao mesmo tempo, eu priorizaria a opção #{best} "
                f"pela maior memória RAM anunciada ({memory[best]} GB). Isso não comprova melhor desempenho geral."
            )
        else:
            same_ram = len(memory) == len(groups) and len(set(memory.values())) == 1
            if same_ram and len(shipping) > 1:
                text += "A RAM é a mesma, mas só alguns preços incluem frete. Eu confirmaria o custo total antes de escolher."
            elif same_ram and len(costs) == len(groups):
                minimum, position = min(costs)
                if sum(cost == minimum for cost, _ in costs) == 1:
                    text += (f"Com a mesma RAM anunciada, eu começaria pela opção #{position} "
                             f"pelo menor preço estimado {basis} ({_fmt_brl(minimum)}). Isso não garante maior desempenho.")
                else:
                    text += "Há empate em RAM e preço mínimo. Vale conferir o processador de cada opção."
            else:
                text += "Não há evidência suficiente para afirmar qual é o melhor."
        if lines:
            text += "\nDados das ofertas exibidas:\n" + "\n".join(lines)
    return ToolRoutingDecision(action="comparar_produtos", local_answer=text)


def route_turn_deterministic(message: str, active_groups: Sequence[Any]) -> ToolRoutingDecision:
    """Roteador determinístico de ferramentas (0 consumo de cota; espelho fiel do Function Calling)."""
    clean = message.strip()
    norm_msg = _norm(clean)
    recommendation = _visible_recommendation(norm_msg.rstrip(" ?!."), active_groups)
    if recommendation is not None:
        return recommendation

    if _VAGUE_GIFT_RE.match(clean):
        return ToolRoutingDecision(
            action="clarify",
            clarification_text=(
                "Claro! Para acertar na sugestão, que tipo de produto a pessoa curte "
                "(ex.: eletrônicos, livros, games, casa, esportes) e até quanto você pretende gastar em R$?"
            ),
            used_llm_tool_call=False,
        )

    if _COMPARE_RE.search(clean):
        refs = _references(norm_msg, active_groups)
        if not refs and (positions := re.search(r"\b(\d+)\s+(?:e|com)\s+(\d+)\b", norm_msg)):
            refs = [f"#{positions[1]}", f"#{positions[2]}"]
        if re.search(r"\b(?:os )?(?:dois|2) primeiros\b", norm_msg) and refs in ([], ["#1"]):
            refs = ["#1", "#2"]
        if not refs and len(active_groups) == 2 and re.search(r"\b(?:os dois|ambos)\b", norm_msg):
            refs = ["#1", "#2"]
        return ToolRoutingDecision(
            action="comparar_produtos",
            ref_a=refs[0] if len(refs) == 2 else None,
            ref_b=refs[1] if len(refs) == 2 else None,
        )

    criteria = read_criteria(clean)
    if any(item.key == "category" for item in criteria) and not _POSITION.search(norm_msg) and (
        any(item.key in {"ceiling", "floor"} for item in criteria)
        or re.match(r"^(?:qual|tem) (?:um |uma )?", norm_msg)
        and not re.search(r"\b(?:esse|este|essa|esta|entrega|frete|garantia|upgrade|bateria|thunderbolt)\b", norm_msg)
    ):
        return ToolRoutingDecision(action="buscar_catalogo", search_query=clean)
    refs = _references(norm_msg, active_groups)
    if _ITEM_QA_RE.search(clean) or (("?" in clean or re.match(r"^(?:qual|quanto|como|tem)\b", norm_msg)) and (
        refs or re.search(r"\b(?:este|esse|esta|essa|item|anuncio|vendedor|garantia|frete)\b", norm_msg)
    )):
        return ToolRoutingDecision(
            action="consultar_ficha_produto",
            ref_a=refs[0] if len(refs) == 1 else ("#0" if refs else None),
            question=clean,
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
                    ref_a=str(args["referencia_a"]) if args.get("referencia_a") else None,
                    ref_b=str(args["referencia_b"]) if args.get("referencia_b") else None,
                    used_llm_tool_call=True,
                )
            if fn_name == "consultar_ficha_produto" and active_groups:
                return ToolRoutingDecision(
                    action="consultar_ficha_produto",
                    ref_a=str(args["referencia_produto"]) if args.get("referencia_produto") else None,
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
