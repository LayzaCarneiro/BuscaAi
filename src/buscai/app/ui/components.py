"""Componentes HTML limpos e fiéis à identidade visual Web 1.0 do BuscaAI."""

from __future__ import annotations

import html
from decimal import Decimal
from typing import Any
from urllib.parse import quote

BUSCAAI = "BuscaAI"
BUSCAAI_ALL_CAPS = "BUSCAAI"
APP_TITLE_FULL = "BuscaAI - Guia de Compras Inteligente"
APP_SUBTITLE_MAIN = "Guia de Compras Inteligente"
APP_SUBTITLE_SYSTEM = "Sistema Semântico de Recomendação"
SLOGAN = "Busca inteligente. Escolhas melhores."
EXTENSION_PROJECT = "Trabalho de Extensão 3"
TEAM_COPYRIGHT = "© Layza, Erley, Gustavo, Jonas e Waldeney - All rights reserved"

CART_SVG = (
    '<svg viewBox="0 0 64 48" width="{w}" height="{h}" shape-rendering="crispEdges" aria-hidden="true">'
    '<rect x="0" y="10" width="14" height="3" fill="#4466FF"/>'
    '<rect x="4" y="17" width="12" height="3" fill="#F5C400"/>'
    '<rect x="2" y="24" width="10" height="3" fill="#4466FF"/>'
    '<path d="M16 4H25L31 30H56" fill="none" stroke="#00008B" stroke-width="3"/>'
    '<polygon points="28,10 60,10 56,30 31,30" fill="#DFE3FF" stroke="#00008B" stroke-width="3"/>'
    '<path d="M37 10V30M45 10V30M53 10V30M30 18H59M31 24H57" stroke="#00008B" stroke-width="1.5"/>'
    '<circle cx="36" cy="40" r="4" fill="#00008B"/><circle cx="52" cy="40" r="4" fill="#00008B"/>'
    "</svg>"
)

TITLEBAR_CART_SVG = (
    '<svg viewBox="0 0 32 24" width="22" height="16" shape-rendering="crispEdges" aria-hidden="true">'
    '<rect x="0" y="5" width="7" height="2" fill="#8EA2FF"/>'
    '<rect x="2" y="9" width="6" height="2" fill="#FFD54A"/>'
    '<rect x="1" y="13" width="5" height="2" fill="#8EA2FF"/>'
    '<path d="M8 2H13L16 15H28" fill="none" stroke="#FFFFFF" stroke-width="2"/>'
    '<polygon points="14,5 30,5 28,15 16,15" fill="#4466FF" stroke="#FFFFFF" stroke-width="1.5"/>'
    '<circle cx="18" cy="20" r="2.2" fill="#FFD54A"/><circle cx="26" cy="20" r="2.2" fill="#FFD54A"/>'
    "</svg>"
)

LOCK_SVG = (
    '<svg viewBox="0 0 28 32" width="24" height="28" shape-rendering="crispEdges" aria-hidden="true">'
    '<path d="M8 14V9C8 5.5 10.5 3 14 3C17.5 3 20 5.5 20 9V14" fill="none" stroke="#222222" stroke-width="2.5"/>'
    '<rect x="4" y="14" width="20" height="15" fill="#F5C400" stroke="#222222" stroke-width="2"/>'
    '<rect x="6" y="16" width="16" height="2" fill="#FFE678"/>'
    '<rect x="12.5" y="19" width="3" height="4" fill="#222222"/>'
    '<rect x="13" y="23" width="2" height="3" fill="#222222"/>'
    "</svg>"
)

HOME_HREF = "?page=home"
HOW_HREF = "?page=como_funciona"
SEARCH_HREF = "?page=busca"
RESULTS_HREF = "?page=resultados"

PROFILE_LABELS: dict[str, str] = {
    "best_value": "Custo-Benefício",
    "best_performance": "Desempenho",
    "lowest_price": "Menor Preço",
    "professional_use": "Uso Profissional",
    "study": "Estudos",
    "everyday_use": "Uso Diário",
}

CRITERION_PT_LABELS: dict[str, str] = {
    "cost_value": "Custo-benefício",
    "budget_fit": "Adequação ao orçamento",
    "technical_fit": "Requisitos técnicos",
    "seller_reliability": "Reputação do vendedor",
    "condition_quality": "Condição do produto",
    "portability": "Portabilidade",
    "logistics": "Frete e entrega",
    "semantic_relevance": "Relevância semântica",
}

CONDITION_PT_LABELS: dict[str, str] = {
    "new": "Novo",
    "brand new": "Novo",
    "open box": "Caixa aberta",
    "new other (see details)": "Caixa aberta",
    "used": "Usado",
    "pre-owned": "Usado",
    "certified - refurbished": "Recondicionado",
    "excellent - refurbished": "Recondicionado",
    "very good - refurbished": "Recondicionado",
    "good - refurbished": "Recondicionado",
    "seller refurbished": "Recondicionado",
    "refurbished": "Recondicionado",
}

# Categorias alinhadas à identidade visual original escolhida pela equipe
CATEGORIES: tuple[tuple[str, str, str], ...] = (
    ("💻", "Informática", "notebook Lenovo 16GB RAM SSD 512GB até R$ 4.800 para programar"),
    ("📺", "Eletrônicos", "fone de ouvido bluetooth com ANC até R$ 1.800"),
    ("📖", "Livros", "livro Clean Code programação até R$ 350"),
    ("🏠", "Casa & Decoração", "cafeteira expresso inox até R$ 1.800"),
    ("⚽", "Esportes", "tênis de corrida amortecimento até R$ 900"),
    ("👕", "Moda", "jaqueta impermeável até R$ 900"),
    ("🎮", "Games", "console videogame portátil OLED até R$ 3.200"),
)

WHY_USE_ITEMS: tuple[str, ...] = (
    "Recomendações personalizadas",
    "Comparação inteligente",
    "Melhores preços e custo-benefício",
    "Validação real por evidência",
)

PIPELINE_STEPS: tuple[tuple[str, str, str], ...] = (
    (
        "1. Compreensão da Intenção (PLN)",
        "Você escreve naturalmente em português (produto, uso, marca, condição e teto em R$). "
        "O extrator semântico estrutura requisitos rígidos e preferências flexíveis em conversa única ou multi-turn.",
        "🔍",
    ),
    (
        "2. Planejamento Determinístico de Busca",
        "O QueryBuilder traduz categorias abertas, especificações técnicas e orçamento (câmbio estimado USD ↔ BRL) "
        "em consultas otimizadas para o catálogo da eBay Browse API.",
        "🧭",
    ),
    (
        "3. Motor Semântico & Deduplicação E5",
        "Embeddings vetoriais (multilingual-e5-small) medem a aderência real ao pedido e agrupam anúncios "
        "do mesmo produto em um único card, preservando todas as ofertas para comparação.",
        "🧠",
    ),
    (
        "4. Validação por Evidências",
        "Anúncios sem comprovação de requisitos obrigatórios, acessórios avulsos ou itens com defeito ('Not Tested') "
        "são descartados; apenas preferências leves podem ser suavizadas com aviso transparente.",
        "🛡️",
    ),
    (
        "5. Reranking Multicritério Explicável",
        "Cada produto recebe nota de 0 a 100 ponderando custo-benefício, aderência técnica, orçamento, "
        "reputação do vendedor e frete, com justificativa objetiva em português.",
        "⭐",
    ),
)

CURRENCY_SYMBOLS = {"BRL": "R$", "USD": "US$", "EUR": "€"}
_CATEGORY_ICON_RULES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("notebook", "laptop", "macbook", "ultrabook"), "💻"),
    (("smartphone", "celular", "iphone", "galaxy"), "📱"),
    (("monitor", "tv", "televisao", "projetor"), "🖥️"),
    (("fone", "headphone", "caixa de som", "soundbar", "microfone"), "🎧"),
    (("livro", "book", "kindle", "e-reader", "leitor"), "📖"),
    (("cafeteira", "coffee", "espresso", "air fryer", "aspirador", "luminaria", "cadeira"), "🏠"),
    (("tenis", "bicicleta", "bola", "patinete", "esporte"), "⚽"),
    (("jaqueta", "casaco", "camiseta", "moletom", "relogio", "oculos", "perfume"), "👕"),
    (("console", "videogame", "video game", "nintendo", "joystick", "controle", "steam"), "🎮"),
    (("camera", "drone", "lente"), "📷"),
    (("teclado", "mouse"), "⌨️"),
)


def _icon_for_category(category_name: str | None) -> str:
    lowered = (category_name or "").casefold()
    for keywords, icon in _CATEGORY_ICON_RULES:
        if any(kw in lowered for kw in keywords):
            return icon
    return "🛒"


def _h(markup: str) -> str:
    return "".join(line.strip() for line in markup.splitlines())


def _text(value: str) -> str:
    """Escapa texto dinâmico preservando quebras de linha e cifrões literais."""
    safe = html.escape(value, quote=True).replace("$", "&#36;")
    return safe.replace("\n", "<br>")


def _safe_http_url(url: str | None) -> str | None:
    if not isinstance(url, str):
        return None
    cleaned = url.strip()
    if cleaned.startswith(("http://", "https://")):
        return html.escape(cleaned, quote=True)
    return None


def _link(label: str, href: str, *, active: bool = False, extra_cls: str = "") -> str:
    classes = []
    if active:
        classes.append("nav-active")
    if extra_cls:
        classes.append(extra_cls)
    cls_attr = f' class="{" ".join(classes)}"' if classes else ""
    return f'<a{cls_attr} href="{href}" target="_self">{label}</a>'


def _short_status_pill(mode_label: str | None) -> str:
    if not mode_label:
        return ""
    is_demo = "demo" in mode_label.casefold()
    dot = '<span class="dot-demo">●</span>' if is_demo else '<span class="dot-live">●</span>'
    text = "Modo Demo" if is_demo else "Catálogo ao vivo"
    return f'<span class="status-pill">{dot}{text}</span>'


# ---------- Cabeçalho e Rodapé fiéis à identidade visual ----------
def title_bar(mode_label: str | None = None) -> str:
    return _h(
        f'<div class="bleed titlebar">'
        f'<div class="titlebar-left">{TITLEBAR_CART_SVG}<span>{APP_TITLE_FULL}</span></div>'
        f"{_short_status_pill(mode_label)}</div>"
    )


def site_header(active_page: str = "home", *, has_results: bool = False) -> str:
    del has_results  # mantido na assinatura por compatibilidade; aba Recomendações fica sempre acessível
    nav_items = [
        _link("Home", HOME_HREF, active=(active_page == "home")),
        _link("Como Funciona", HOW_HREF, active=(active_page == "como_funciona")),
        _link("Buscar", SEARCH_HREF, active=(active_page == "busca")),
        _link("Recomendações", RESULTS_HREF, active=(active_page == "resultados")),
    ]

    return _h(
        f"""
        <div class="bw">
        <div class="site-head">
        <a class="brand" href="{HOME_HREF}" target="_self">{CART_SVG.format(w=56, h=40)}
        <div>
          <div class="brand-name">{BUSCAAI_ALL_CAPS}</div>
          <div class="brand-tag">{SLOGAN}</div>
        </div></a>
        <nav class="site-nav">{"".join(nav_items)}</nav>
        <div class="seal">
          {LOCK_SVG}
          <div>
            <div class="seal-title">COMPRA CONSCIENTE</div>
            <div class="seal-sub">Ofertas validadas por evidência</div>
          </div>
        </div>
        </div>
        <div class="rule"></div>
        </div>
        """
    )


def header(mode_label: str | None = None, *, active_page: str = "home", has_results: bool = False) -> str:
    return title_bar(mode_label) + site_header(active_page, has_results=has_results)


def footer() -> str:
    sep = '<span class="sep">|</span>'
    return _h(
        '<div class="footer-block"><div class="bleed footbar">'
        f"<span><b>{BUSCAAI}</b> — {SLOGAN}</span>"
        f"{sep}<span>{EXTENSION_PROJECT}</span>"
        f"{sep}<span>{_text(TEAM_COPYRIGHT)}</span>"
        "</div></div>"
    )


# ---------- Tela: Home ----------
def categories_box() -> str:
    items = "".join(
        f'<li><span class="ico">{icon}</span>{_link(name, f"{SEARCH_HREF}&amp;q={quote(sample)}")}</li>'
        for icon, name, sample in CATEGORIES
    )
    return _h(
        f"""
        <div class="bw box">
        <div class="box-h">Categorias</div>
        <ul>
          {items}
          <li class="cat-more">{_link("» Ver todas (busca livre)", SEARCH_HREF)}</li>
        </ul>
        </div>
        """
    )


def why_use_box() -> str:
    items = "".join(
        f'<li><span class="why-check">✔</span><span>{_text(item)}</span></li>'
        for item in WHY_USE_ITEMS
    )
    return _h(
        f"""
        <div class="bw box">
        <div class="box-h">Por que usar o BuscaAI?</div>
        <ul class="why-list">{items}</ul>
        </div>
        """
    )


def home_stage_top() -> str:
    cart = CART_SVG.format(w=58, h=42)
    pillars = (
        f'<div class="hero-pillars">'
        f'<span>🔍 {_link("Busque", SEARCH_HREF)}</span>'
        f'<span>📖 {_link("Compare", HOW_HREF)}</span>'
        f'<span>⭐ {_link("Recomende", RESULTS_HREF)}</span>'
        f'<span>📊 {_link("Economize", SEARCH_HREF)}</span>'
        f"</div>"
    )
    return _h(
        f"""
        <div class="bw stage-top">
          <div class="hero-title"><span>{BUSCAAI}</span>{cart}</div>
          <div class="hero-headings">
            <div class="hero-h1">{APP_SUBTITLE_MAIN}</div>
            <div class="hero-h2">{APP_SUBTITLE_SYSTEM}</div>
          </div>
          {pillars}
        </div>
        """
    )


def home_stage_bottom() -> str:
    return _h(
        f"""
        <div class="bw stage-bottom">
          <div class="novo-strip">
            <span class="novo-badge">NOVO!</span>
            <span>Agora com busca semântica aberta em qualquer categoria!</span>
            {_link("Saiba mais", HOW_HREF)}
          </div>
        </div>
        """
    )


def home_body() -> str:
    """Versão consolidada HTML do palco principal (mantida para testes e inspeção rápida)."""
    return _h(
        f'<div class="home-grid"><div>{categories_box()}</div>'
        f"<div>{home_stage_top()}{home_stage_bottom()}</div>"
        f"<div>{why_use_box()}</div></div>"
    )


# ---------- Tela: Como Funciona (Arquitetura + Créditos de Extensão 3) ----------
def how_it_works_page() -> str:
    steps_html = "".join(
        f'<div class="how-step">'
        f'<div class="how-ico">{icon}</div>'
        f'<div><div class="how-step-title">{_text(title)}</div>'
        f'<div class="how-step-desc">{_text(desc)}</div></div>'
        f"</div>"
        for title, desc, icon in PIPELINE_STEPS
    )
    return _h(
        f"""
        <div class="bw how-wrap">
          <div class="box">
            <div class="win-h">
              <span>Como Funciona — {APP_SUBTITLE_SYSTEM}</span>
              <span class="win-meta">{SLOGAN}</span>
            </div>
            <div class="how-body">
              <div class="how-intro">
                Diferente de buscadores comuns que dependem apenas de palavras-chave exatas ou ordenam
                cegamente pelo menor preço, o <b>{BUSCAAI}</b> interpreta sua necessidade em linguagem natural,
                valida especificações técnicas por evidência e explica cada recomendação.
              </div>
              <div class="how-grid">{steps_html}</div>
              <div class="how-credits">
                <div>
                  <div class="how-credits-title">{EXTENSION_PROJECT} — {APP_TITLE_FULL}</div>
                  <div class="how-credits-sub"><i>"{SLOGAN}"</i> · {_text(TEAM_COPYRIGHT)}</div>
                </div>
                <a class="btn-sm" href="{SEARCH_HREF}" target="_self">🔍 Testar o BuscaAI agora</a>
              </div>
            </div>
          </div>
        </div>
        """
    )


# ---------- Tela: Busca ----------
def window_header(title: str, meta: str | None = None) -> str:
    right = f'<span class="win-meta">{_text(meta)}</span>' if meta else ""
    return f'<div class="win-h"><span>{_text(title)}</span>{right}</div>'


def chat_log(messages: list[dict[str, str]], typing: bool = False) -> str:
    rows = []
    for m in messages:
        role = "user" if m["role"] == "user" else "agent"
        who = "Você" if role == "user" else BUSCAAI
        rows.append(
            f'<div class="msg {role}"><div class="bubble"><span class="who">{who}</span>{_text(m["text"])}</div></div>'
        )
    if typing:
        rows.append(
            f'<div class="msg agent"><div class="bubble"><span class="who">{BUSCAAI}</span>'
            'Buscando e validando ofertas<span class="dots"><i></i><i></i><i></i></span></div></div>'
        )
    if rows:
        inner = f'<div class="chat-inner">{"".join(rows)}</div>'
    else:
        inner = (
            '<div class="chat-empty">'
            f"<b>{SLOGAN}</b>"
            "<small>Descreva o produto, como pretende usar e até quanto quer gastar em R&#36;, "
            "ou escolha um dos atalhos rápidos abaixo.</small>"
            "</div>"
        )
    return _h(f'<div class="chat-scroll">{inner}</div>')


def placeholder_box(title: str, text: str) -> str:
    return _h(
        f"""
        <div class="page-fill"><div class="box" style="width:100%;max-width:460px">
        <div class="box-h">{_text(title)}</div>
        <div style="padding:16px;font-size:14px">{_text(text)}</div>
        </div></div>
        """
    )


# ---------- Utilitários monetários e de ordenação ----------
def currency_symbol(code: str | None) -> str:
    code = (code or "").upper()
    return CURRENCY_SYMBOLS.get(code, code)


def format_money(value: Decimal | float | int | str, currency: str | None = None) -> str:
    number = Decimal(str(value)).quantize(Decimal("0.01"))
    text = f"{number:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{currency_symbol(currency)} {text}".strip()


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def effective_group_price_brl(group: Any) -> Decimal | None:
    sb = getattr(group, "score_breakdown", None)
    if sb is not None and getattr(sb, "total_cost_brl", None) is not None:
        return Decimal(str(sb.total_cost_brl))
    offers = getattr(group, "offers", None) or []
    if offers:
        rep = offers[0]
        est = getattr(rep, "estimated_price_brl", None)
        if est is not None and getattr(est, "amount", None) is not None:
            return Decimal(str(est.amount))
        if getattr(rep, "currency", None) == "BRL" and getattr(rep, "price", None) is not None:
            return Decimal(str(rep.price))
    if hasattr(group, "price") and getattr(group, "price") is not None:
        return Decimal(str(group.price))
    return None


def effective_seller_pct(group: Any) -> float:
    offers = getattr(group, "offers", None) or []
    if offers and offers[0].seller and offers[0].seller.feedback_percentage is not None:
        return float(offers[0].seller.feedback_percentage)
    return 0.0


def _translate_condition(raw_cond: str | None) -> str | None:
    if not raw_cond:
        return None
    cleaned = raw_cond.strip()
    return CONDITION_PT_LABELS.get(cleaned.casefold(), cleaned)


def _build_xray_drawer(group: Any, score_pct: int) -> str:
    criteria = getattr(group.score_breakdown, "criteria", None) or []
    active_rows: list[str] = []
    for crit in criteria:
        if not crit.available or crit.effective_weight <= 0 or crit.normalized_score is None:
            continue
        label = CRITERION_PT_LABELS.get(crit.name, crit.name)
        sub_pct = int(round(float(crit.normalized_score) * 100))
        weight_pct = int(round(float(crit.effective_weight) * 100))
        active_rows.append(
            f'<div class="crit-mini-row">'
            f"<span>{_text(label)} <small>({weight_pct}% do peso)</small></span>"
            f"<b>{sub_pct}/100</b></div>"
        )
    for trade in (group.explanation.tradeoffs or [])[:2]:
        active_rows.append(f'<div class="crit-mini-row"><span>⚖ {_text(trade)}</span><span></span></div>')

    if not active_rows:
        return ""
    return (
        f'<details class="retro-details">'
        f"<summary>▸ Detalhes da avaliação ({score_pct}/100)</summary>"
        f'<div class="details-box">{"".join(active_rows)}</div>'
        f"</details>"
    )


def _build_offers_drawer(offers: list[Any]) -> str:
    if len(offers) <= 1:
        return ""
    rows: list[str] = []
    for off in offers[:5]:
        price_txt = (
            format_money(off.estimated_price_brl.amount, "BRL")
            if off.estimated_price_brl is not None
            else format_money(off.price, off.currency)
        )
        cond_txt = _translate_condition(off.condition) or "—"
        seller_txt = off.seller.username if off.seller and off.seller.username else "Vendedor eBay"
        prefix = "★ " if off.is_best_offer_in_group else ""
        safe_url = _safe_http_url(off.item_web_url)
        link = (
            f'<a href="{safe_url}" target="_blank" rel="noopener noreferrer">Abrir ↗</a>'
            if safe_url
            else ""
        )
        rows.append(
            f'<div class="offer-cmp-row">'
            f"<span><b>{_text(prefix + price_txt)}</b> · {_text(cond_txt)} · {_text(seller_txt)}</span>"
            f"{link}</div>"
        )
    return (
        f'<details class="retro-details">'
        f"<summary>▸ Comparar as {len(offers)} ofertas deste produto</summary>"
        f'<div class="details-box">{"".join(rows)}</div>'
        f"</details>"
    )


def ranked_group_row(group: Any, index: int = 0) -> str:
    """Card limpo e escaneável para um produto ranqueado."""
    offers = list(getattr(group, "offers", None) or [])
    rep = offers[0] if offers else None
    cat = getattr(group, "detected_category", None) or ""
    icon = _icon_for_category(cat)

    img_html = icon
    if rep is not None:
        safe_img = _safe_http_url(getattr(rep, "image_url", None))
        if safe_img:
            img_html = f'<img src="{safe_img}" alt="" loading="lazy">'

    rank_num = getattr(group, "rank", index + 1)
    is_top = rank_num == 1 and index == 0
    rank_cls = "rank-tag gold" if is_top else "rank-tag"
    rank_txt = "🏆 #1" if is_top else f"#{rank_num}"

    score_pct = max(0, min(100, int(round(float(group.score_breakdown.final_score) * 100))))
    strict = getattr(group, "approval_state", "") == "strictly_approved"
    badge_html = (
        '<span class="badge-inline">✔ Verificado</span>'
        if strict
        else '<span class="badge-inline partial">Dados parciais</span>'
    )

    meta_parts: list[str] = [badge_html]
    if rep is not None:
        cond_pt = _translate_condition(rep.condition)
        if cond_pt:
            meta_parts.append(_text(cond_pt))
        if rep.brand:
            meta_parts.append(_text(rep.brand))
        if rep.shipping and rep.shipping.known:
            if rep.shipping.free_shipping:
                meta_parts.append("Frete grátis")
            elif rep.shipping.cost is not None:
                meta_parts.append(f"Frete {_text(format_money(rep.shipping.cost, rep.shipping.currency or 'USD'))}")
        if rep.seller and rep.seller.known and rep.seller.feedback_percentage is not None:
            pct = f"{Decimal(str(rep.seller.feedback_percentage)):.1f}".replace(".", ",")
            meta_parts.append(f"Vendedor {_text(pct)}%")
    offer_count = getattr(group, "offer_count", len(offers))
    if offer_count > 1:
        meta_parts.append(f"<b>{offer_count} ofertas</b>")

    sep_html = '<span class="meta-sep">·</span>'
    meta_line = f'<div class="prod-meta">{sep_html.join(meta_parts)}</div>'

    exp = group.explanation
    hl_lines: list[str] = []
    for reason in (exp.reasons or []):
        if "custo total verificado" in reason.casefold() and len(exp.reasons) > 1:
            continue
        hl_lines.append(f'<div class="hl-item"><span class="hl-ok">✔</span>{_text(reason)}</div>')
        if len(hl_lines) >= 2:
            break
    if not hl_lines and exp.reasons:
        hl_lines.append(f'<div class="hl-item"><span class="hl-ok">✔</span>{_text(exp.reasons[0])}</div>')

    important_warns = [*(exp.warnings or []), *(exp.missing_data or [])]
    if important_warns:
        hl_lines.append(f'<div class="hl-item"><span class="hl-warn">!</span>{_text(important_warns[0])}</div>')
    highlights_html = f'<div class="prod-highlights">{"".join(hl_lines)}</div>' if hl_lines else ""

    safe_link = _safe_http_url(rep.item_web_url) if rep is not None else None
    raw_title = group.canonical_title
    short_title = raw_title if len(raw_title) <= 95 else raw_title[:92].rsplit(" ", 1)[0] + "..."
    title_inner = (
        f'<a href="{safe_link}" target="_blank" rel="noopener noreferrer">{_text(short_title)}</a>'
        if safe_link
        else _text(short_title)
    )

    price_brl = effective_group_price_brl(group)
    if price_brl is not None:
        main_price = format_money(price_brl, "BRL")
        sub_parts: list[str] = []
        if rep is not None and rep.currency != "BRL":
            sub_parts.append(f"est. {format_money(rep.price, rep.currency)}")
        sub_parts.append("c/ frete" if group.score_breakdown.shipping_known else "frete à parte")
        sub_price = " · ".join(sub_parts)
    elif rep is not None:
        main_price = format_money(rep.price, rep.currency)
        sub_price = "preço original"
    else:
        main_price = "—"
        sub_price = ""

    link_btn = (
        f'<a class="offer-btn" href="{safe_link}" target="_blank" rel="noopener noreferrer">Ver anúncio ↗</a>'
        if safe_link
        else ""
    )

    xray_html = _build_xray_drawer(group, score_pct)
    offers_html = _build_offers_drawer(offers)
    card_cls = "prod top-pick" if is_top else "prod"

    return _h(
        f"""
        <div class="{card_cls}">
          <div class="prod-thumb-wrap">
            <div class="{rank_cls}">{rank_txt}</div>
            <div class="prod-img">{img_html}</div>
          </div>
          <div class="prod-main">
            <div class="prod-title">{title_inner}</div>
            {meta_line}
            {highlights_html}
            <div style="display:flex;gap:14px;flex-wrap:wrap">{xray_html}{offers_html}</div>
          </div>
          <div class="prod-price">
            <div class="price">{_text(main_price)}</div>
            <div class="price-sub">{_text(sub_price)}</div>
            <div class="score-wrap">
              <div class="score-label">Nota {score_pct}/100</div>
              <div class="score-bar"><div class="score-fill" style="width:{score_pct}%"></div></div>
            </div>
            {link_btn}
          </div>
        </div>
        """
    )


def results_panel(
    page_groups: list[Any],
    *,
    count: int,
    total_offers: int,
    rejected_count: int = 0,
    filtered: bool = False,
    warnings: list[str] | None = None,
    relaxations: list[Any] | None = None,
    min_price_brl: Decimal | None = None,
    first_index: int = 0,
) -> str:
    del rejected_count, warnings
    meta_parts = [_plural(count, "produto", "produtos")]
    if min_price_brl is not None and count > 0:
        meta_parts.append(f"a partir de {format_money(min_price_brl, 'BRL')}")
    elif total_offers > count:
        meta_parts.append(_plural(total_offers, "oferta", "ofertas"))

    header_html = (
        f'<div class="win-h"><span>Recomendações Ordenadas</span>'
        f'<span class="win-meta">{" · ".join(meta_parts)}</span></div>'
    )

    banner_html = ""
    if relaxations:
        fields = ", ".join(str(getattr(r, "field", "")) for r in relaxations if getattr(r, "field", ""))
        if fields:
            banner_html = (
                f'<div class="res-banner">↺ Algumas preferências flexíveis ({_text(fields)}) '
                "foram suavizadas para ampliar as opções; seus requisitos obrigatórios foram mantidos.</div>"
            )

    if page_groups:
        body = "".join(ranked_group_row(g, first_index + i) for i, g in enumerate(page_groups))
    elif filtered:
        body = (
            '<div class="res-empty">Nenhum produto dentro dessa faixa de preço.<br>'
            "Ajuste ou limpe o filtro ao lado.</div>"
        )
    else:
        body = '<div class="res-empty">Nenhum produto elegível encontrado para essa busca.</div>'
    return _h(f'{header_html}{banner_html}<div class="prod-list">{body}</div>')


def page_info(start: int, end: int, count: int) -> str:
    text = "Nenhum produto" if count == 0 else f"Mostrando {start}–{end} de {_plural(count, 'produto', 'produtos')}"
    return f'<div class="page-info">{text}</div>'


def search_summary_box(
    search_resp: Any,
    *,
    applied_budget_brl: Decimal | None = None,
    last_user_query: str | None = None,
) -> str:
    """Resumo lateral enxuto sem excesso de avisos repetidos."""
    profile_code = getattr(search_resp, "profile_id", None) or ""
    profile_label = PROFILE_LABELS.get(profile_code, profile_code or "Padrão")
    cat = getattr(search_resp, "detected_category", None)
    rate_info = getattr(search_resp, "exchange_rate_info", None)

    rows = [
        ("Pedido:", last_user_query),
        ("Categoria:", cat.capitalize() if isinstance(cat, str) else None),
        ("Prioridade:", profile_label),
        ("Teto:", format_money(applied_budget_brl, "BRL") if applied_budget_brl is not None else None),
        (
            "Filtrados:",
            f"{search_resp.rejected_count} fora dos critérios"
            if getattr(search_resp, "rejected_count", 0)
            else None,
        ),
    ]
    body = "".join(
        f'<div class="crit-row"><b>{_text(label)}</b>{_text(str(value))}</div>'
        for label, value in rows
        if value
    )

    foot = ""
    if rate_info is not None and getattr(rate_info, "rate", None) is not None:
        foot = (
            f'<div class="crit-foot">Câmbio estimado: US&#36; 1 = {_text(format_money(rate_info.rate, "BRL"))} '
            "(valores em R&#36; são estimativas sem tributos de importação).</div>"
        )

    return _h(
        f'<div class="crit"><div class="crit-h">Resumo da Busca</div>'
        f'<div class="crit-body">{body}{foot}</div></div>'
    )
