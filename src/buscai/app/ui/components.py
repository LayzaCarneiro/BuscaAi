"""Componentes HTML limpos e fiéis à identidade visual Web 1.0 do BuscaAI."""

from __future__ import annotations

import html
import re
from decimal import Decimal
from typing import Any
from urllib.parse import quote

BUSCAAI = "BuscaAI"
BUSCAAI_ALL_CAPS = "BUSCAAI"
APP_TITLE_FULL = "BuscaAI - Guia de Compras Inteligente"
APP_SUBTITLE_MAIN = "Guia de Compras Inteligente"
APP_SUBTITLE_SYSTEM = "Sistema Semântico de Recomendação"
SLOGAN = "Busca inteligente. Escolhas melhores."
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
    "cost_value": "Preço e custo-benefício",
    "budget_fit": "Dentro do seu orçamento",
    "technical_fit": "Atende ao que você pediu",
    "seller_reliability": "Avaliação do vendedor",
    "condition_quality": "Estado do produto",
    "portability": "Fácil de transportar",
    "logistics": "Frete e entrega",
    "semantic_relevance": "Combina com sua busca",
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
    "Escolhas seguras e sem pegadinhas",
)

HOW_SVG_CHAT = (
    '<svg viewBox="0 0 104 76" width="104" height="76" shape-rendering="crispEdges" aria-hidden="true">'
    '<rect x="10" y="10" width="58" height="42" fill="#DFE3FF" stroke="#00008B" stroke-width="2"/>'
    '<rect x="14" y="14" width="50" height="30" fill="#FFFFFF" stroke="#7A7A6E" stroke-width="1"/>'
    '<rect x="18" y="20" width="32" height="4" fill="#0000B8"/>'
    '<rect x="18" y="28" width="24" height="4" fill="#4466FF"/>'
    '<rect x="45" y="27" width="3" height="6" fill="#D42020"/>'
    '<rect x="30" y="52" width="18" height="6" fill="#9A988B" stroke="#00008B" stroke-width="1.5"/>'
    '<rect x="22" y="58" width="34" height="4" fill="#00008B"/>'
    '<rect x="52" y="8" width="44" height="26" fill="#FBF9D4" stroke="#00008B" stroke-width="2"/>'
    '<polygon points="58,34 66,34 56,42" fill="#FBF9D4" stroke="#00008B" stroke-width="1.5"/>'
    '<text x="74" y="25" text-anchor="middle" font-family="Tahoma,sans-serif" font-size="10" font-weight="bold" fill="#00008B">R&#36; 4k</text>'
    "</svg>"
)

HOW_SVG_FILTER = (
    '<svg viewBox="0 0 104 76" width="104" height="76" shape-rendering="crispEdges" aria-hidden="true">'
    '<rect x="10" y="10" width="54" height="16" fill="#EAF7EA" stroke="#166E16" stroke-width="2"/>'
    '<rect x="15" y="16" width="28" height="4" fill="#166E16"/>'
    '<text x="55" y="22" text-anchor="middle" font-family="Tahoma,sans-serif" font-size="11" font-weight="bold" fill="#166E16">✔</text>'
    '<rect x="10" y="31" width="54" height="15" fill="#FBEAEA" stroke="#A81818" stroke-width="1.5"/>'
    '<rect x="15" y="37" width="26" height="3" fill="#A81818"/>'
    '<text x="55" y="42" text-anchor="middle" font-family="Tahoma,sans-serif" font-size="10" font-weight="bold" fill="#A81818">✕</text>'
    '<rect x="10" y="50" width="54" height="16" fill="#EAF7EA" stroke="#166E16" stroke-width="2"/>'
    '<rect x="15" y="56" width="32" height="4" fill="#166E16"/>'
    '<text x="55" y="62" text-anchor="middle" font-family="Tahoma,sans-serif" font-size="11" font-weight="bold" fill="#166E16">✔</text>'
    '<circle cx="75" cy="34" r="15" fill="#DFE3FF" fill-opacity="0.8" stroke="#00008B" stroke-width="3"/>'
    '<line x1="85" y1="45" x2="96" y2="58" stroke="#00008B" stroke-width="4"/>'
    "</svg>"
)

HOW_SVG_RANK = (
    '<svg viewBox="0 0 104 76" width="104" height="76" shape-rendering="crispEdges" aria-hidden="true">'
    '<rect x="12" y="38" width="24" height="28" fill="#DFE3FF" stroke="#00008B" stroke-width="2"/>'
    '<text x="24" y="55" text-anchor="middle" font-family="Tahoma,sans-serif" font-size="11" font-weight="bold" fill="#00008B">#2</text>'
    '<rect x="39" y="22" width="26" height="44" fill="#F5C400" stroke="#00008B" stroke-width="2"/>'
    '<text x="52" y="45" text-anchor="middle" font-family="Tahoma,sans-serif" font-size="12" font-weight="bold" fill="#00008B">#1</text>'
    '<text x="52" y="17" text-anchor="middle" font-family="Tahoma,sans-serif" font-size="13" fill="#D49000">★</text>'
    '<rect x="68" y="46" width="24" height="20" fill="#F6F4EA" stroke="#00008B" stroke-width="2"/>'
    '<text x="80" y="60" text-anchor="middle" font-family="Tahoma,sans-serif" font-size="11" font-weight="bold" fill="#333">#3</text>'
    '<line x1="6" y1="66" x2="98" y2="66" stroke="#00008B" stroke-width="2"/>'
    "</svg>"
)

HOW_SVG_DECIDE = (
    '<svg viewBox="0 0 104 76" width="104" height="76" shape-rendering="crispEdges" aria-hidden="true">'
    '<rect x="10" y="12" width="56" height="50" fill="#FFFFFF" stroke="#00008B" stroke-width="2"/>'
    '<rect x="16" y="19" width="30" height="5" fill="#0000B8"/>'
    '<rect x="16" y="29" width="42" height="4" fill="#166E16"/>'
    '<rect x="16" y="37" width="36" height="4" fill="#166E16"/>'
    '<rect x="16" y="47" width="26" height="9" fill="#0000A0"/>'
    '<circle cx="76" cy="26" r="14" fill="#FBF9D4" stroke="#00008B" stroke-width="2"/>'
    '<text x="76" y="31" text-anchor="middle" font-family="Tahoma,sans-serif" font-size="14" font-weight="bold" fill="#00008B">?</text>'
    '<circle cx="80" cy="52" r="13" fill="#EAF7EA" stroke="#166E16" stroke-width="2"/>'
    '<text x="80" y="57" text-anchor="middle" font-family="Tahoma,sans-serif" font-size="13" font-weight="bold" fill="#166E16">✔</text>'
    "</svg>"
)

PIPELINE_STEPS: tuple[tuple[str, str, str, str], ...] = (
    ("PASSO 1", "Peça do seu jeito", "Diga o produto, o uso e até quanto quer gastar.", HOW_SVG_CHAT),
    ("PASSO 2", "Filtro sem pegadinha", "Cortamos repetidos, defeitos e o que passa do limite.", HOW_SVG_FILTER),
    ("PASSO 3", "Nota de 0 a 100", "Comparamos preço c/ frete, estado e vendedor.", HOW_SVG_RANK),
    ("PASSO 4", "Decida rápido", "Veja prós, alertas sinceros e tire dúvidas da ficha.", HOW_SVG_DECIDE),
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
    (("gta", "grand theft auto", "jogo", "ps5", "xbox"), "🕹️"),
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
    collapsed = " ".join(line.strip() for line in markup.splitlines() if line.strip())
    return re.sub(r">\s+<", "><", collapsed)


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
    del has_results
    nav_items = [
        _link("Home", HOME_HREF, active=(active_page == "home")),
        _link("Como Funciona", HOW_HREF, active=(active_page == "como_funciona")),
        _link(
            "Buscar &amp; Recomendações",
            RESULTS_HREF if active_page == "resultados" else SEARCH_HREF,
            active=(active_page in {"busca", "resultados"}),
        ),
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
            <div class="seal-title">COMPRA INTELIGENTE</div>
            <div class="seal-sub">Anúncios checados para você</div>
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
            <span>Agora com recomendações ainda mais inteligentes!</span>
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


# ---------- Tela: Como Funciona (Visual, curta e ilustrada) ----------
def how_it_works_page() -> str:
    cards: list[str] = []
    for badge, title, desc, svg_art in PIPELINE_STEPS:
        cards.append(
            f'<div class="how-card">'
            f'<div class="how-badge">{_text(badge)}</div>'
            f'<div class="how-art">{svg_art}</div>'
            f'<div class="how-step-title">{_text(title)}</div>'
            f'<div class="how-step-desc">{_text(desc)}</div>'
            f"</div>"
        )
    steps_html = "".join(cards)
    return _h(
        f"""
        <div class="bw how-wrap">
          <div class="box">
            <div class="win-h">
              <span>Como Funciona — {APP_SUBTITLE_SYSTEM}</span>
              <span class="win-meta">{SLOGAN}</span>
            </div>
            <div class="how-body">
              <div class="how-cards-grid">{steps_html}</div>
              <table class="sxs-how-table">
                <thead>
                  <tr>
                    <th class="sxs-crit-col">O que muda</th>
                    <th class="sxs-old-head">✕ Busca Comum</th>
                    <th class="sxs-new-head">✔ Com o {BUSCAAI}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td class="sxs-crit-cell">Como pedir</td>
                    <td class="sxs-old-cell">Siglas técnicas e dezenas de filtros</td>
                    <td class="sxs-new-cell"><b>1 frase simples</b>, como você fala</td>
                  </tr>
                  <tr>
                    <td class="sxs-crit-cell">Resultados</td>
                    <td class="sxs-old-cell">30 abas abertas e itens repetidos</td>
                    <td class="sxs-new-cell"><b>Ofertas iguais unidas</b> em 1 card</td>
                  </tr>
                  <tr>
                    <td class="sxs-crit-cell">Pegadinhas</td>
                    <td class="sxs-old-cell">Capas soltas e itens "no estado"</td>
                    <td class="sxs-new-cell"><b>Filtra defeitos</b> e o que passa do teto</td>
                  </tr>
                  <tr>
                    <td class="sxs-crit-cell">Decisão</td>
                    <td class="sxs-old-cell">Só joga pelo menor preço</td>
                    <td class="sxs-new-cell"><b>Nota 0–100</b>, prós, alertas e tira-dúvidas</td>
                  </tr>
                </tbody>
              </table>
              <div class="how-credits">
                <div>
                  <div class="how-credits-title">{APP_TITLE_FULL}</div>
                  <div class="how-credits-sub"><i>"{SLOGAN}"</i> · {_text(TEAM_COPYRIGHT)}</div>
                </div>
                <a class="btn-sm" href="{SEARCH_HREF}" target="_self">🔍 Testar agora</a>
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


LIVE_SEARCH_STEPS: tuple[tuple[str, str], ...] = (
    ("prepare_intent_and_plan", "Interpretando seu pedido e critérios técnicos"),
    ("search_products", "Buscando ofertas ao vivo e câmbio PTAX"),
    ("process_semantics", "Unificando anúncios repetidos por semântica"),
    ("validate_candidates", "Filtrando pegadinhas, defeitos e orçamento"),
    ("rank_candidates", "Calculando notas (0–100) e preparando parecer"),
)

LIVE_RAG_STEPS: tuple[tuple[str, str], ...] = (
    ("rag_lookup", "Consultando ficha técnica oficial do anúncio"),
    ("rag_verify", "Verificando evidências oficiais sem inventar dados"),
)


def live_step_progress_html(
    active_step: str,
    completed_steps: list[str] | tuple[str, ...] | set[str] = (),
    *,
    active_label: str | None = None,
) -> str:
    """Renderiza painel retrô estilo anos 2000 com barra segmentada e etapas ao vivo."""
    is_rag = active_step in {"rag_lookup", "rag_verify"}
    plan = LIVE_RAG_STEPS if is_rag else LIVE_SEARCH_STEPS
    mapped_active = "rank_candidates" if active_step == "explain_results" else active_step
    plan_codes = [code for code, _ in plan]

    active_idx = plan_codes.index(mapped_active) if mapped_active in plan_codes else 0
    done_set = set(completed_steps)
    for prior_code in plan_codes[:active_idx]:
        done_set.add(prior_code)

    total = len(plan)
    step_num = min(active_idx + 1, total)
    total_blocks = 10
    filled_blocks = max(1, round((step_num / total) * total_blocks))
    segs = "".join(
        f'<i class="lp-seg{" on" if b < filled_blocks else ""}"></i>'
        for b in range(total_blocks)
    )

    step_rows: list[str] = []
    for idx, (code, default_text) in enumerate(plan):
        if idx == active_idx:
            shown = active_label if (active_label and code == mapped_active) else default_text
            step_rows.append(
                f'<div class="lp-row curr"><span class="lp-ico">▶</span>'
                f'<span>{_text(shown)}<span class="dots"><i></i><i></i><i></i></span></span></div>'
            )
        elif code in done_set or idx < active_idx:
            step_rows.append(
                f'<div class="lp-row done"><span class="lp-ico">✔</span>'
                f"<span>{_text(default_text)}</span></div>"
            )
        else:
            step_rows.append(
                f'<div class="lp-row todo"><span class="lp-ico">○</span>'
                f"<span>{_text(default_text)}</span></div>"
            )

    head_title = "Tira-dúvidas na ficha oficial" if is_rag else "Busca ao vivo em andamento"
    return _h(
        f'<div class="live-prog">'
        f'<div class="lp-head"><b>{_text(head_title)}</b><span>Etapa {step_num}/{total}</span></div>'
        f'<div class="lp-bar">{segs}</div>'
        f'<div class="lp-list">{"".join(step_rows)}</div>'
        f"</div>"
    )


def chat_log(
    messages: list[dict[str, str]],
    typing: bool = False,
    *,
    live_progress: dict[str, Any] | None = None,
) -> str:
    rows = []
    for m in messages:
        role = "user" if m["role"] == "user" else "agent"
        who = "Você" if role == "user" else BUSCAAI
        rows.append(
            f'<div class="msg {role}"><div class="bubble"><span class="who">{who}</span>{_text(m["text"])}</div></div>'
        )
    if typing:
        if live_progress and live_progress.get("active_step"):
            prog_inner = live_step_progress_html(
                str(live_progress["active_step"]),
                live_progress.get("completed_steps", ()),
                active_label=live_progress.get("active_label"),
            )
            rows.append(
                f'<div class="msg agent"><div class="bubble lp-bubble"><span class="who">{BUSCAAI}</span>'
                f"{prog_inner}</div></div>"
            )
        else:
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


_RELAX_FIELD_PT: dict[str, str] = {
    "brand": "marca preferida",
    "brands": "marca preferida",
    "condition": "estado do produto",
    "model": "modelo específico",
    "features": "detalhes secundários",
    "use_cases": "uso sugerido",
}


def _translate_condition(raw_cond: str | None) -> str | None:
    if not raw_cond:
        return None
    cleaned = raw_cond.strip()
    return CONDITION_PT_LABELS.get(cleaned.casefold(), cleaned)


def _humanize_reason(raw_reason: str) -> str | None:
    """Reescreve justificativas técnicas do motor em frases naturais de compra."""
    text = raw_reason.strip()
    low = text.casefold()
    if not text:
        return None
    if "ofertas distintas preservadas" in low or "melhor oferta selecionada:" in low:
        return None
    if low.startswith("atende aos critérios técnicos verificados:"):
        raw_items = [item.strip().rstrip(".") for item in text.split(":", 1)[1].split(",")]
        clean_items: list[str] = []
        for item in raw_items:
            ilow = item.casefold()
            if ilow.startswith("categoria:") or ilow in {"condição funcional", "orçamento"}:
                continue
            if ilow.startswith("condição:"):
                cond_val = item.split(":", 1)[1].strip()
                clean_items.append(f"Estado {(_translate_condition(cond_val) or cond_val).lower()}")
            else:
                clean_items.append(item)
        if clean_items:
            return f"Atende ao que você pediu: {', '.join(clean_items)}."
        return "Atende ao tipo de produto e ao limite de valor que você pediu."
    if low.startswith("condição verificada:"):
        raw_cond = text.split(":", 1)[1].strip().rstrip(".")
        base_cond = raw_cond.split("(")[0].strip()
        cond_pt = _translate_condition(base_cond) or base_cond
        if cond_pt.casefold() == "novo":
            return "Produto anunciado como novo."
        return f"Estado anunciado: {cond_pt.lower()}."
    if low.startswith("vendedor com boa reputação"):
        pct_match = re.search(r"(\d+(?:[.,]\d+)?)\s*%", text)
        if pct_match:
            pct_pt = pct_match.group(1).replace(".", ",")
            return f"Vendedor bem avaliado ({pct_pt}% de avaliações positivas)."
        return "Vendedor com histórico positivo de avaliações."
    if "custo total verificado de r$" in low:
        return "Bom equilíbrio entre preço e qualidade para o seu perfil."
    if "preço do item de r$" in low:
        return "Bom valor pelo produto (frete a consultar no anúncio)."
    return text


def _humanize_warning(raw_warn: str) -> str:
    """Converte avisos técnicos do validador em dicas simples para o comprador."""
    text = raw_warn.strip()
    low = text.casefold()
    if "frete não informado" in low:
        return "Valor do frete a confirmar diretamente no anúncio."
    if "cobertura parcial de evidências" in low:
        return "Alguns detalhes não constam na ficha — vale conferir na página do vendedor."
    if "contradição" in low:
        return "Há diferença entre o título e a ficha do anúncio; confira os detalhes antes de comprar."
    if low.startswith("não foi possível confirmar "):
        missing_item = text[len("Não foi possível confirmar ") :].rstrip(".")
        return f"Vale confirmar no anúncio: {missing_item}."
    if low == "reputação do vendedor não informada.":
        return "Avaliação do vendedor não informada no anúncio."
    if low == "condição do produto não informada.":
        return "Estado do produto (novo/usado) a confirmar no anúncio."
    return text


def _humanize_tradeoff(raw_trade: str) -> str:
    text = raw_trade.strip()
    low = text.casefold()
    if low.startswith("preferências não atendidas:"):
        rest = text.split(":", 1)[1].strip()
        return f"Ponto de atenção: não traz {rest}"
    return text


def _short_product_name(title: str, max_chars: int = 52) -> str:
    cleaned = " ".join(title.strip().split())
    if len(cleaned) <= max_chars:
        return cleaned
    return cleaned[: max_chars - 3].rsplit(" ", 1)[0] + "..."


def _extract_verified_facts(group: Any, rep: Any) -> dict[str, Any]:
    """Extrai fatos técnicos estritamente observados no título e nos critérios validados."""
    probe_parts = [str(getattr(group, "canonical_title", "") or "")]
    if rep is not None:
        probe_parts.append(str(getattr(rep, "title", "") or ""))
        val = getattr(rep, "validation", None)
        for crit in getattr(val, "criteria", None) or ():
            if getattr(crit, "status", "") == "satisfied" and getattr(crit, "evidence", None):
                probe_parts.append(str(crit.evidence))
    probe = " | ".join(p for p in probe_parts if p)

    ram_match = re.search(r"\b(\d{1,3})\s*gb(?:\s*de)?\s*ram\b", probe, re.IGNORECASE)
    ssd_match = re.search(r"\b(\d{1,4})\s*(tb|gb)\s*(?:nvme\s*)?ssd\b", probe, re.IGNORECASE)
    gpu_match = re.search(
        r"\b((?:rtx|gtx|radeon\s+rx)\s*\d{3,4}(?:\s*ti|\s*super)?)\b",
        probe,
        re.IGNORECASE,
    )
    hz_match = re.search(r"\b(120|144|165|240)\s*hz\b", probe, re.IGNORECASE)
    storage_phone_match = re.search(r"\b(128|256|512)\s*gb\b", probe, re.IGNORECASE)

    ssd_label: str | None = None
    if ssd_match:
        ssd_label = f"SSD de {ssd_match.group(1)} {ssd_match.group(2).upper()}"

    return {
        "ram_gb": int(ram_match.group(1)) if ram_match else None,
        "ssd_label": ssd_label,
        "gpu_label": gpu_match.group(1).upper() if gpu_match else None,
        "has_dedicated_gpu": gpu_match is not None,
        "has_anc": bool(re.search(r"\b(?:anc|noise\s*cancel\w*)\b", probe, re.IGNORECASE)),
        "has_bluetooth": bool(re.search(r"\b(?:bluetooth|wireless)\b", probe, re.IGNORECASE)),
        "refresh_hz": int(hz_match.group(1)) if hz_match else None,
        "has_4k_or_qhd": bool(re.search(r"\b(?:4k|uhd|qhd|1440p|2160p)\b", probe, re.IGNORECASE)),
        "has_ips_or_oled": bool(re.search(r"\b(?:oled|amoled|ips)\b", probe, re.IGNORECASE)),
        "has_5g": bool(re.search(r"\b5g\b", probe, re.IGNORECASE)),
        "storage_label": f"{storage_phone_match.group(1)} GB" if storage_phone_match else None,
    }


def _build_goal_connected_reason(
    group: Any,
    rep: Any,
    *,
    user_query: str | None,
    applied_budget_brl: Decimal | None,
) -> str | None:
    """Traduz especificações técnicas verificadas no 'porquê' prático para o objetivo do usuário."""
    if not user_query:
        return None
    q_low = user_query.casefold()
    facts = _extract_verified_facts(group, rep)

    spec_bits: list[str] = []
    if facts["gpu_label"]:
        spec_bits.append(f"placa dedicada {facts['gpu_label']}")
    if facts["ram_gb"]:
        spec_bits.append(f"{facts['ram_gb']} GB de RAM")
    if facts["ssd_label"]:
        spec_bits.append(str(facts["ssd_label"]))
    if facts["refresh_hz"]:
        spec_bits.append(f"tela {facts['refresh_hz']} Hz")
    elif facts["has_4k_or_qhd"] and facts["has_ips_or_oled"]:
        spec_bits.append("painel de alta definição")
    if facts["has_anc"]:
        spec_bits.append("cancelamento ativo de ruído (ANC)")
    if not spec_bits and facts["has_5g"] and facts["storage_label"]:
        spec_bits.append(f"{facts['storage_label']} de espaço e 5G")

    wants_3d = any(k in q_low for k in ("modelagem", "3d", "render", "blender", "autocad", "arquitetura", "edição de vídeo"))
    wants_code = any(k in q_low for k in ("program", "computação", "computacao", "desenvolv", "software"))
    wants_game = any(k in q_low for k in ("jogar", "jogo", "gamer", "gaming"))
    wants_study = any(k in q_low for k in ("estud", "faculdade", "universidade", "aula"))
    wants_work = any(k in q_low for k in ("trabalh", "home office", "escritório", "escritorio", "reuni"))
    wants_quiet = any(k in q_low for k in ("barulh", "avião", "aviao", "foco", "concentra"))

    goal_label: str | None = None
    if wants_3d:
        goal_label = "modelagem 3D e projetos gráficos"
    elif wants_code and wants_game:
        goal_label = "programar e jogar"
    elif wants_code and wants_study:
        goal_label = "faculdade de computação e código"
    elif wants_code:
        goal_label = "programação e multitarefa"
    elif wants_game:
        goal_label = "jogos com fluidez"
    elif wants_quiet:
        goal_label = "focar em locais barulhentos"
    elif wants_work:
        goal_label = "rotina de trabalho"
    elif wants_study:
        goal_label = "estudos e aulas"

    if goal_label and spec_bits:
        joined_specs = " e ".join(spec_bits[:2]) if len(spec_bits) <= 2 else f"{spec_bits[0]}, {spec_bits[1]} e {spec_bits[2]}"
        return f"Boa escolha para {goal_label}: já traz {joined_specs}."

    price_brl = effective_group_price_brl(group)
    if applied_budget_brl is not None and price_brl is not None and price_brl <= applied_budget_brl:
        saving = applied_budget_brl - price_brl
        if saving >= Decimal("150"):
            return f"Fica {format_money(saving, 'BRL')} abaixo do seu limite de orçamento."
    return None


def _build_honest_tradeoff(
    group: Any,
    rep: Any,
    *,
    user_query: str | None,
) -> str | None:
    """Gera um ponto de transparência honesto ancorado nos fatos reais do anúncio."""
    exp = getattr(group, "explanation", None)
    raw_trades = list(getattr(exp, "tradeoffs", None) or ())
    if raw_trades:
        return _humanize_tradeoff(raw_trades[0])

    q_low = (user_query or "").casefold()
    cat_low = (getattr(group, "detected_category", None) or "").casefold()
    facts = _extract_verified_facts(group, rep)

    if cat_low == "notebook" and not facts["has_dedicated_gpu"]:
        if any(k in q_low for k in ("modelagem", "3d", "render", "blender", "edição de vídeo")):
            return "Transparência: usa vídeo integrado; para 3D pesado, considere uma opção com placa dedicada (RTX)."
        if any(k in q_low for k in ("jogar", "jogo", "gamer", "gaming")):
            return "Transparência: roda bem jogos leves/casuais no vídeo integrado, mas não traz placa dedicada para jogos pesados."

    if rep is not None:
        if rep.shipping and rep.shipping.known and not rep.shipping.free_shipping and (rep.shipping.cost or 0) > 0:
            return "Ponto de atenção: o frete é cobrado à parte (já incluído no valor estimado em R$)."
        cond_pt = _translate_condition(rep.condition)
        if cond_pt in {"Usado", "Recondicionado", "Caixa aberta"}:
            return f"Transparência: anunciado como {cond_pt.lower()}, o que ajuda a manter o preço menor."
    return None


def _build_decision_guide_banner(all_groups: list[Any], *, ai_summary: str | None = None) -> str:
    """Faixa enxuta no topo dos resultados para eliminar fadiga de decisão em segundos."""
    if not all_groups:
        return ""
    if ai_summary and ai_summary.strip():
        return f'<div class="decision-guide">💡 <b>Parecer do Assistente:</b> {_text(ai_summary.strip())}</div>'
    top = all_groups[0]
    top_name = _short_product_name(str(getattr(top, "canonical_title", "Opção #1")))
    top_price = effective_group_price_brl(top)
    top_score = max(0, min(100, int(round(float(top.score_breakdown.final_score) * 100))))
    top_price_txt = format_money(top_price, "BRL") if top_price is not None else None

    if len(all_groups) == 1:
        price_clause = f" por <b>{_text(top_price_txt)}</b>" if top_price_txt else ""
        return (
            f'<div class="decision-guide">💡 <b>Recomendação direta:</b> '
            f"<b>{_text(top_name)}</b>{price_clause} (nota {top_score}/100) foi a opção que cumpriu todos os seus critérios.</div>"
        )

    priced_groups = [(g, effective_group_price_brl(g)) for g in all_groups]
    valid_priced = [(g, p) for g, p in priced_groups if p is not None]
    cheapest_group, cheapest_price = (
        min(valid_priced, key=lambda item: item[1]) if valid_priced else (None, None)
    )

    top_id = getattr(top, "product_group_id", None) or id(top)
    cheap_id = (getattr(cheapest_group, "product_group_id", None) or id(cheapest_group)) if cheapest_group else None

    if (
        cheapest_group is not None
        and cheapest_price is not None
        and top_price is not None
        and cheap_id != top_id
        and cheapest_price < top_price
    ):
        cheap_name = _short_product_name(str(getattr(cheapest_group, "canonical_title", "Alternativa")), 44)
        return (
            f'<div class="decision-guide">💡 <b>Para decidir sem dúvida:</b> '
            f"<b>#1 {_text(top_name)}</b> ({_text(format_money(top_price, 'BRL'))}, nota {top_score}/100) "
            f"é a escolha mais completa para o seu perfil; se quiser gastar menos, "
            f"<b>{_text(cheap_name)}</b> sai por <b>{_text(format_money(cheapest_price, 'BRL'))}</b>.</div>"
        )

    price_part = f"{_text(top_price_txt)}, " if top_price_txt else ""
    return (
        f'<div class="decision-guide">💡 <b>Para decidir sem dúvida:</b> '
        f"<b>#1 {_text(top_name)}</b> ({price_part}nota {top_score}/100) "
        "lidera tanto na avaliação geral quanto no menor preço entre as opções aprovadas.</div>"
    )


def _build_xray_drawer(group: Any, score_pct: int) -> str:
    criteria = getattr(group.score_breakdown, "criteria", None) or []
    active_rows: list[str] = []
    for crit in criteria:
        if not crit.available or crit.effective_weight <= 0 or crit.normalized_score is None:
            continue
        label = CRITERION_PT_LABELS.get(crit.name, crit.name)
        sub_pct = int(round(float(crit.normalized_score) * 100))
        active_rows.append(
            f'<div class="crit-mini-row">'
            f"<span>{_text(label)}</span>"
            f"<b>{sub_pct}/100</b></div>"
        )
    for trade in (group.explanation.tradeoffs or [])[:2]:
        active_rows.append(
            f'<div class="crit-mini-row"><span>⚖ {_text(_humanize_tradeoff(trade))}</span><span></span></div>'
        )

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


def _build_specs_drawer(rep: Any) -> str:
    """Gaveta discreta com as especificações oficiais do anúncio (quando disponíveis)."""
    if rep is None:
        return ""
    raw_aspects = getattr(rep, "aspects", None)
    if not isinstance(raw_aspects, dict) or not raw_aspects:
        return ""
    rows: list[str] = []
    for k, vals in list(raw_aspects.items())[:8]:
        if isinstance(vals, (list, tuple)) and vals:
            rows.append(
                f'<div class="crit-mini-row">'
                f"<span><b>{_text(str(k))}:</b></span>"
                f"<span>{_text(', '.join(str(v) for v in vals))}</span></div>"
            )
    short_desc = getattr(rep, "short_description", None)
    if isinstance(short_desc, str) and short_desc.strip():
        rows.append(f'<div class="crit-mini-row"><span>{_text(short_desc.strip())}</span><span></span></div>')
    if not rows:
        return ""
    return (
        f'<details class="retro-details">'
        f"<summary>▸ Ficha do anúncio</summary>"
        f'<div class="details-box">{"".join(rows)}</div>'
        f"</details>"
    )


def ranked_group_row(
    group: Any,
    index: int = 0,
    *,
    user_query: str | None = None,
    applied_budget_brl: Decimal | None = None,
) -> str:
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
        '<span class="badge-inline">✔ Atende ao pedido</span>'
        if strict
        else '<span class="badge-inline partial">Confira detalhes</span>'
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
    goal_reason = _build_goal_connected_reason(
        group,
        rep,
        user_query=user_query,
        applied_budget_brl=applied_budget_brl,
    )
    if goal_reason:
        hl_lines.append(f'<div class="hl-item"><span class="hl-ok">✔</span>{_text(goal_reason)}</div>')

    raw_reasons = list(exp.reasons or [])
    for reason in raw_reasons:
        if "custo total verificado" in reason.casefold() and len(raw_reasons) > 1:
            continue
        friendly = _humanize_reason(reason)
        if friendly and (not goal_reason or not friendly.startswith("Atende ao que você pediu:")):
            hl_lines.append(f'<div class="hl-item"><span class="hl-ok">✔</span>{_text(friendly)}</div>')
        if len(hl_lines) >= 2:
            break
    if not hl_lines and raw_reasons:
        fallback_reason = _humanize_reason(raw_reasons[0])
        if fallback_reason:
            hl_lines.append(f'<div class="hl-item"><span class="hl-ok">✔</span>{_text(fallback_reason)}</div>')

    honest_trade = _build_honest_tradeoff(group, rep, user_query=user_query)
    important_warns = [*(exp.warnings or []), *(exp.missing_data or [])]
    if honest_trade:
        hl_lines.append(f'<div class="hl-item"><span class="hl-trade">⚖</span>{_text(honest_trade)}</div>')
    elif important_warns:
        friendly_warn = _humanize_warning(important_warns[0])
        hl_lines.append(f'<div class="hl-item"><span class="hl-warn">!</span>{_text(friendly_warn)}</div>')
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
    specs_html = _build_specs_drawer(rep)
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
            <div style="display:flex;gap:14px;flex-wrap:wrap">{xray_html}{specs_html}{offers_html}</div>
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
    all_groups: list[Any] | None = None,
    user_query: str | None = None,
    applied_budget_brl: Decimal | None = None,
    ai_summary: str | None = None,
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

    guide_source = all_groups if all_groups is not None else page_groups
    guide_html = _build_decision_guide_banner(guide_source, ai_summary=ai_summary) if page_groups else ""

    banner_html = ""
    if relaxations:
        raw_fields = [str(getattr(r, "field", "")).strip() for r in relaxations if getattr(r, "field", "")]
        pt_fields = list(
            dict.fromkeys(_RELAX_FIELD_PT.get(f.casefold(), f) for f in raw_fields if f)
        )
        if pt_fields:
            banner_html = (
                f'<div class="res-banner">↺ Para mostrar mais boas opções, flexibilizamos '
                f"{_text(', '.join(pt_fields))}, mantendo tudo o que era essencial no seu pedido.</div>"
            )

    if page_groups:
        body = "".join(
            ranked_group_row(
                g,
                first_index + i,
                user_query=user_query,
                applied_budget_brl=applied_budget_brl,
            )
            for i, g in enumerate(page_groups)
        )
    elif filtered:
        body = (
            '<div class="res-empty">Nenhum produto dentro dessa faixa de preço.<br>'
            "Ajuste ou limpe o filtro ao lado.</div>"
        )
    else:
        body = '<div class="res-empty">Nenhuma opção disponível para essa combinação no momento.</div>'
    return _h(f'{header_html}{guide_html}{banner_html}<div class="prod-list">{body}</div>')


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

    rejected = getattr(search_resp, "rejected_count", 0)
    rows = [
        ("Pedido:", last_user_query),
        ("Categoria:", cat.capitalize() if isinstance(cat, str) else None),
        ("Prioridade:", profile_label),
        ("Limite:", format_money(applied_budget_brl, "BRL") if applied_budget_brl is not None else None),
        (
            "Deixados de fora:",
            f"{rejected} anúncio" + ("s" if rejected > 1 else "") + " fora do pedido"
            if rejected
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
        source_code = str(getattr(rate_info, "source", "") or "").strip().lower()
        updated_at = str(getattr(rate_info, "updated_at", "") or "").strip()
        rate_txt = _text(format_money(rate_info.rate, "BRL"))
        if source_code == "bcb_ptax":
            ref_part = (
                f" · boletim {_text(updated_at)}"
                if updated_at and updated_at.lower() not in {"unknown", "bcb_ptax"}
                else ""
            )
            foot = (
                f'<div class="crit-foot">Valores em R&#36; pelo câmbio PTAX/Banco Central '
                f"(US&#36; 1 = {rate_txt}{ref_part}, sem taxas de importação).</div>"
            )
        else:
            foot = (
                f'<div class="crit-foot">Valores em R&#36; convertidos para referência '
                f"(US&#36; 1 = {rate_txt}, sem taxas de importação).</div>"
            )

    return _h(
        f'<div class="crit"><div class="crit-h">Resumo da Busca</div>'
        f'<div class="crit-body">{body}{foot}</div></div>'
    )


def rag_answer_box(
    *,
    product_title: str,
    question: str,
    answer: str,
    grounded: bool,
) -> str:
    """Caixa de resposta do Tira-Dúvidas Técnico RAG com selo explícito de fidelidade."""
    seal = (
        '<span class="badge-inline">✔ Confirmado na ficha do anúncio</span>'
        if grounded
        else '<span class="badge-inline partial">! Não informado pelo vendedor (zero invenção)</span>'
    )
    short_p = _short_product_name(product_title, 56)
    return _h(
        f"""
        <div class="rag-answer">
          <div class="rag-answer-head">
            <b>{_text(short_p)}</b>
            {seal}
          </div>
          <div class="rag-q">Pergunta: <i>"{_text(question)}"</i></div>
          <div class="rag-a">{_text(answer)}</div>
        </div>
        """
    )


def _extract_sxs_spec_map(group: Any, rep: Any) -> dict[str, str]:
    """Normaliza atributos técnicos principais para alinhamento linha a linha no SxS."""
    facts = _extract_verified_facts(group, rep)
    raw_aspects = getattr(rep, "aspects", None) if rep is not None else None
    asp: dict[str, str] = {}
    if isinstance(raw_aspects, dict):
        for k, vals in raw_aspects.items():
            if isinstance(vals, (list, tuple)) and vals:
                asp[str(k).strip().casefold()] = ", ".join(str(v) for v in vals if str(v).strip())

    def _pick(*keys: str) -> str | None:
        for key in keys:
            if key in asp and asp[key]:
                return asp[key]
        return None

    spec_rows: dict[str, str] = {}
    proc = _pick("processor", "cpu", "processor type")
    if proc:
        spec_rows["Processador"] = proc

    ram = _pick("ram size", "ram", "memory") or (f"{facts['ram_gb']} GB" if facts["ram_gb"] else None)
    if ram:
        spec_rows["Memória RAM"] = ram

    storage = _pick("ssd capacity", "storage capacity", "hard drive capacity") or facts["ssd_label"] or facts["storage_label"]
    if storage:
        spec_rows["Armazenamento"] = str(storage)

    gpu = _pick("gpu", "graphics processing type") or facts["gpu_label"]
    if gpu:
        spec_rows["Vídeo / GPU"] = str(gpu)

    screen = _pick("screen size", "display size", "maximum resolution", "display type")
    if screen:
        spec_rows["Tela"] = screen

    bat = _pick("battery")
    if bat:
        spec_rows["Bateria"] = bat

    ports = _pick("ports", "connectivity", "features")
    if ports:
        spec_rows["Conexões / Recursos"] = ports

    warr = _pick("manufacturer warranty", "warranty")
    if warr:
        spec_rows["Garantia"] = warr

    return spec_rows


def sxs_product_comparison(group_a: Any, group_b: Any) -> str:
    """Matriz visual Side-by-Side (SxS) destacando vencedores e diferenças entre dois produtos."""
    offers_a = list(getattr(group_a, "offers", None) or [])
    offers_b = list(getattr(group_b, "offers", None) or [])
    rep_a = offers_a[0] if offers_a else None
    rep_b = offers_b[0] if offers_b else None

    title_a = _short_product_name(str(getattr(group_a, "canonical_title", "Opção A")), 50)
    title_b = _short_product_name(str(getattr(group_b, "canonical_title", "Opção B")), 50)
    url_a = _safe_http_url(getattr(rep_a, "item_web_url", None)) if rep_a else None
    url_b = _safe_http_url(getattr(rep_b, "item_web_url", None)) if rep_b else None

    price_a = effective_group_price_brl(group_a)
    price_b = effective_group_price_brl(group_b)
    score_a = max(0, min(100, int(round(float(group_a.score_breakdown.final_score) * 100))))
    score_b = max(0, min(100, int(round(float(group_b.score_breakdown.final_score) * 100))))

    badges_a: list[str] = []
    badges_b: list[str] = []
    if score_a > score_b:
        badges_a.append('<span class="sxs-pill win">🏆 Melhor nota</span>')
    elif score_b > score_a:
        badges_b.append('<span class="sxs-pill win">🏆 Melhor nota</span>')
    if price_a is not None and price_b is not None:
        if price_a < price_b:
            badges_a.append('<span class="sxs-pill save">💰 Mais barato</span>')
        elif price_b < price_a:
            badges_b.append('<span class="sxs-pill save">💰 Mais barato</span>')

    head_a_link = f'<a href="{url_a}" target="_blank" rel="noopener noreferrer">{_text(title_a)} ↗</a>' if url_a else _text(title_a)
    head_b_link = f'<a href="{url_b}" target="_blank" rel="noopener noreferrer">{_text(title_b)} ↗</a>' if url_b else _text(title_b)

    # 1. Linha de Preço com cálculo exato da economia
    price_a_txt = _text(format_money(price_a, "BRL")) if price_a is not None else "—"
    price_b_txt = _text(format_money(price_b, "BRL")) if price_b is not None else "—"
    p_cls_a = p_cls_b = ""
    if price_a is not None and price_b is not None and price_a != price_b:
        diff = abs(price_a - price_b)
        diff_badge = f' <span class="sxs-delta">(-{_text(format_money(diff, "BRL"))})</span>'
        if price_a < price_b:
            p_cls_a = " sxs-win"
            price_a_txt = f"<b>{price_a_txt}</b>{diff_badge}"
        else:
            p_cls_b = " sxs-win"
            price_b_txt = f"<b>{price_b_txt}</b>{diff_badge}"

    # 2. Linha de Nota com barra visual lado a lado
    s_cls_a = " sxs-win" if score_a > score_b else ""
    s_cls_b = " sxs-win" if score_b > score_a else ""
    score_cell_a = (
        f'<div class="sxs-score-line"><b>{score_a}/100</b>'
        + (f' <span class="sxs-delta">(+{score_a - score_b} pts)</span>' if score_a > score_b else "")
        + f'</div><div class="score-bar"><div class="score-fill" style="width:{score_a}%"></div></div>'
    )
    score_cell_b = (
        f'<div class="sxs-score-line"><b>{score_b}/100</b>'
        + (f' <span class="sxs-delta">(+{score_b - score_a} pts)</span>' if score_b > score_a else "")
        + f'</div><div class="score-bar"><div class="score-fill" style="width:{score_b}%"></div></div>'
    )

    # 3. Frete e prazo
    def _ship_info(rep: Any) -> tuple[str, bool]:
        sh = getattr(rep, "shipping", None) if rep else None
        if sh and getattr(sh, "known", False):
            free = bool(getattr(sh, "free_shipping", False))
            base = "Frete grátis" if free else (
                f"Frete {format_money(sh.cost, sh.currency or 'USD')}" if getattr(sh, "cost", None) is not None else "A consultar"
            )
            days = getattr(sh, "estimated_max_days", None)
            if days:
                base += f" · até {days} dias"
            return base, free
        return "A confirmar no anúncio", False

    ship_a_txt, free_a = _ship_info(rep_a)
    ship_b_txt, free_b = _ship_info(rep_b)
    sh_cls_a = " sxs-win" if free_a and not free_b else ""
    sh_cls_b = " sxs-win" if free_b and not free_a else ""

    # 4. Estado e Vendedor
    cond_a = _translate_condition(getattr(rep_a, "condition", None)) or "—"
    cond_b = _translate_condition(getattr(rep_b, "condition", None)) or "—"
    cond_diff_cls = " sxs-diff-row" if cond_a != cond_b else ""

    pct_a = effective_seller_pct(group_a)
    pct_b = effective_seller_pct(group_b)
    sel_a = f"{pct_a:.1f}% de aprovação".replace(".", ",") if pct_a > 0 else "Não informado"
    sel_b = f"{pct_b:.1f}% de aprovação".replace(".", ",") if pct_b > 0 else "Não informado"
    sel_cls_a = " sxs-win" if pct_a > pct_b and pct_a > 0 else ""
    sel_cls_b = " sxs-win" if pct_b > pct_a and pct_b > 0 else ""

    # 5. Linhas de especificações alinhadas (destacando onde há diferença!)
    specs_a = _extract_sxs_spec_map(group_a, rep_a)
    specs_b = _extract_sxs_spec_map(group_b, rep_b)
    all_spec_keys = list(dict.fromkeys([*specs_a.keys(), *specs_b.keys()]))
    spec_trs: list[str] = []
    for key in all_spec_keys:
        val_a = specs_a.get(key, "—")
        val_b = specs_b.get(key, "—")
        is_diff = val_a.casefold() != val_b.casefold()
        row_cls = ' class="sxs-diff-row"' if is_diff else ""
        diff_dot = ' <span class="sxs-diff-tag">≠</span>' if is_diff else ""
        spec_trs.append(
            f"<tr{row_cls}>"
            f'<td class="sxs-crit-cell">{_text(key)}{diff_dot}</td>'
            f"<td>{_text(val_a)}</td>"
            f"<td>{_text(val_b)}</td>"
            f"</tr>"
        )

    # 6. Veredito direto de 1 linha
    if score_a >= score_b and (price_a is None or price_b is None or price_a <= price_b):
        verdict = f"<b>{_text(title_a)}</b> vence tanto na nota geral quanto no custo."
    elif score_b > score_a and (price_a is None or price_b is None or price_b <= price_a):
        verdict = f"<b>{_text(title_b)}</b> vence tanto na nota geral quanto no custo."
    else:
        top_t = title_a if score_a >= score_b else title_b
        cheap_t = title_a if (price_a or Decimal("999999")) < (price_b or Decimal("999999")) else title_b
        verdict = f"Escolha <b>{_text(top_t)}</b> pelo conjunto mais completo, ou <b>{_text(cheap_t)}</b> para gastar menos."

    same_model_note = ""
    raw_ta = str(getattr(group_a, "canonical_title", "")).strip().casefold()
    raw_tb = str(getattr(group_b, "canonical_title", "")).strip().casefold()
    if raw_ta and raw_ta == raw_tb:
        same_model_note = (
            '<div class="cmp-warn-banner">⚠ Atenção: as duas opções escolhidas têm exatamente o mesmo título/modelo — '
            "abaixo estão apenas eventuais diferenças de oferta, frete ou vendedor.</div>"
        )

    return _h(
        f"""
        <div class="sxs-wrap">
          <div class="sxs-title-bar">
            <b>⚖ Comparação Lado a Lado (SxS)</b>
            <span class="sxs-legend"><span class="sxs-win-dot">■</span> Vantagem direta · <span class="sxs-diff-tag">≠</span> Diferença na ficha</span>
          </div>
          {same_model_note}
          <table class="sxs-table">
            <thead>
              <tr>
                <th class="sxs-crit-col">Critério</th>
                <th class="sxs-prod-col">
                  <div class="sxs-prod-head">{head_a_link}</div>
                  <div class="sxs-badges">{"".join(badges_a)}</div>
                </th>
                <th class="sxs-prod-col">
                  <div class="sxs-prod-head">{head_b_link}</div>
                  <div class="sxs-badges">{"".join(badges_b)}</div>
                </th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td class="sxs-crit-cell">Preço estimado</td>
                <td class="sxs-price-cell{p_cls_a}">{price_a_txt}</td>
                <td class="sxs-price-cell{p_cls_b}">{price_b_txt}</td>
              </tr>
              <tr>
                <td class="sxs-crit-cell">Nota BuscaAI</td>
                <td class="{s_cls_a.strip()}">{score_cell_a}</td>
                <td class="{s_cls_b.strip()}">{score_cell_b}</td>
              </tr>
              <tr>
                <td class="sxs-crit-cell">Frete e prazo</td>
                <td class="{sh_cls_a.strip()}">{_text(ship_a_txt)}</td>
                <td class="{sh_cls_b.strip()}">{_text(ship_b_txt)}</td>
              </tr>
              <tr class="{cond_diff_cls.strip()}">
                <td class="sxs-crit-cell">Estado</td>
                <td>{_text(cond_a)}</td>
                <td>{_text(cond_b)}</td>
              </tr>
              <tr>
                <td class="sxs-crit-cell">Vendedor</td>
                <td class="{sel_cls_a.strip()}">{_text(sel_a)}</td>
                <td class="{sel_cls_b.strip()}">{_text(sel_b)}</td>
              </tr>
              {"".join(spec_trs)}
            </tbody>
          </table>
          <div class="sxs-verdict">🎯 {verdict}</div>
        </div>
        """
    )


def same_product_warning_box(product_label: str | None = None) -> str:
    """Aviso claro e visível quando o usuário tenta comparar o mesmo produto com ele mesmo."""
    detail = f" (<b>{_text(product_label)}</b>)" if product_label else ""
    return _h(
        f"""
        <div class="cmp-warn-box">
          <b>⚠ Produtos iguais selecionados:</b> você escolheu o mesmo item nas duas colunas{detail}.
          Selecione uma <b>opção diferente</b> na coluna ao lado para comparar as diferenças!
        </div>
        """
    )


def comparison_answer_box(comparison_text: str) -> str:
    """Caixa limpa para avisos ou texto simples de comparação."""
    return _h(
        f"""
        <div class="rag-answer">
          <div class="rag-answer-head"><b>⚖ Comparação Lado a Lado</b></div>
          <div class="rag-a">{_text(comparison_text)}</div>
        </div>
        """
    )
