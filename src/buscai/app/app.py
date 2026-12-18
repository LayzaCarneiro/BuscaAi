"""BuscaAI - Interface Streamlit anos 2000 fiel à identidade visual e integrada ao pipeline v0.2.0.

Execução a partir da raiz do repositório:
    streamlit run src/buscai/app/app.py
"""

from __future__ import annotations

import math
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import streamlit as st

_APP_DIR = Path(__file__).resolve().parent
_SRC_DIR = _APP_DIR.parents[1]
for _candidate_path in (str(_SRC_DIR), str(_APP_DIR)):
    if _candidate_path not in sys.path:
        sys.path.insert(0, _candidate_path)

from buscai.api.chat import ram_evidence_note  # noqa: E402
from buscai.app.service.agent_gateway import (  # noqa: E402
    GatewayMode,
    ask_agent,
    ask_product_rag_gateway,
    inspect_gateway_status,
    verify_admin_passcode,
)
from buscai.app.service.chat_state import ChatState, search_summary, value as criterion_value  # noqa: E402
from buscai.app.ui import components as c  # noqa: E402
from buscai.app.ui.retro_select import retro_selectbox  # noqa: E402
from buscai.app.ui.styles import GLOBAL_CSS  # noqa: E402
from buscai.search.quota import RequestCallBudget  # noqa: E402

PAGE_SIZE = 5
ENTRY_PAGES = ("home", "como_funciona", "busca", "resultados")

PROFILE_OPTIONS: tuple[tuple[str, str], ...] = (
    ("auto", "Automático (pelo seu texto)"),
    ("best_value", "Melhor Custo-Benefício"),
    ("best_performance", "Melhor Desempenho"),
    ("lowest_price", "Menor Preço"),
    ("professional_use", "Uso Profissional"),
    ("study", "Estudos"),
    ("everyday_use", "Uso no Dia a Dia"),
)

SORT_OPTIONS: tuple[tuple[str, str], ...] = (
    ("score", "Recomendação BuscaAI (Nota)"),
    ("price_asc", "Menor preço estimado"),
    ("seller_desc", "Melhor reputação do vendedor"),
)

QUICK_EXAMPLES: tuple[tuple[str, str], ...] = (
    ("💻 Notebook p/ programar", "notebook Lenovo 16GB RAM SSD 512GB até R$ 4.800 para programar"),
    ("🕹️ GTA 6", "jogo GTA 6 PS5 mídia física até R$ 600"),
    ("📖 Livro Clean Code", "livro Clean Code programação até R$ 350"),
    ("🎮 Console Portátil", "console videogame portátil OLED até R$ 3.200"),
)

st.set_page_config(
    page_title="BuscaAI - Guia de Compras Inteligente",
    page_icon="🛒",
    layout="wide",
    initial_sidebar_state="collapsed",
)


def parse_price(text: str) -> Decimal | None:
    """Converte '1500', '1.500,50' ou 'R$ 1.500' em Decimal. Vazio -> None."""
    value = text.strip().replace("R$", "").replace("r$", "").replace(" ", "")
    if not value:
        return None
    if "," in value:
        value = value.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", value):
        value = value.replace(".", "")
    try:
        number = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError(value) from exc
    if not number.is_finite() or number < 0:
        raise ValueError(value)
    return number


def navigate_to(page: str) -> None:
    """Navega entre páginas internas mantendo st.session_state e query_params alinhados."""
    target = page if page in ENTRY_PAGES else "home"
    st.session_state.page = target
    st.session_state.last_url_page = target
    st.query_params["page"] = target


def queue_user_message(message: str, *, profile_code: str | None = None) -> None:
    ss = st.session_state
    clean_msg = message.strip()
    if not clean_msg:
        return
    state = ss.chat_state
    ss.pending_profile_changed = profile_code is not None and profile_code != ss.selected_profile
    ss.pending_profile = profile_code if profile_code not in (None, "auto") else None
    ss.turn_id += 1
    sr = extract_search_response(ss.search_result)
    ss.pending_products = tuple(ordered_products(sr)) if sr is not None and state.references_valid else ()
    ss.pending_generation = state.generation
    ss.chat_error = None
    # Mantém a página unificada (não esconde resultados existentes ao enviar nova mensagem no chat!)
    target_page = "resultados" if ss.get("search_result") is not None else "busca"
    navigate_to(target_page)
    ss.messages.append({"role": "user", "text": clean_msg})
    ss.pending_user_text = clean_msg
    ss.pending_budget = None
    ss.awaiting_agent = True


def start_fresh_search(message: str, *, profile_code: str | None = None) -> None:
    """Inicia uma nova busca limpa (ex.: clique em Categoria na Home ou busca direta)."""
    reset_conversation()
    queue_user_message(message, profile_code=profile_code)


def init_state() -> None:
    ss = st.session_state
    raw_url_page = st.query_params.get("page")
    valid_url_page = raw_url_page if raw_url_page in ENTRY_PAGES else None

    ss.setdefault("page", valid_url_page or "home")
    ss.setdefault("last_url_page", valid_url_page)
    if valid_url_page is not None and valid_url_page != ss.last_url_page:
        ss.page = valid_url_page
        ss.last_url_page = valid_url_page

    ss.setdefault("messages", [])
    # O estado desta sessão possui seu próprio histórico higienizado.
    ss.pop("llm_history", None)
    ss.setdefault("awaiting_agent", False)
    ss.setdefault("pending_user_text", "")
    ss.setdefault("pending_budget", None)
    ss.setdefault("pending_profile", None)
    ss.setdefault("pending_profile_changed", False)
    ss.setdefault("pending_products", ())
    ss.setdefault("pending_generation", None)
    ss.setdefault("selected_profile", "auto")
    ss.setdefault("sort_by", "score")
    ss.setdefault("chat_error", None)
    ss.setdefault("search_result", None)
    ss.setdefault("last_user_query", None)
    ss.setdefault("filters", {"min": None, "max": None})
    ss.setdefault("filter_error", None)
    ss.setdefault("filter_nonce", 0)
    ss.setdefault("result_page", 1)
    ss.setdefault("mode_override", None)
    ss.setdefault("admin_unlocked", False)
    ss.setdefault("admin_error", None)
    ss.setdefault("ai_summary", None)
    ss.setdefault("rag_qa_result", None)
    ss.setdefault("cmp_result", None)
    ss.setdefault("last_executed_steps", [])
    ss.setdefault("turn_id", 0)

    status = inspect_gateway_status(mode_override=ss.mode_override)
    if "chat_state" not in ss:
        ss.chat_state = ChatState(status.effective_mode, results_stale=ss.search_result is not None)
        ss.awaiting_agent = False
    elif ss.chat_state.mode != status.effective_mode:
        reset_conversation()
    ss.mode_label = status.mode_label

    prefill_query = st.query_params.get("q", "").strip()
    if prefill_query:
        st.query_params.pop("q", None)
        start_fresh_search(prefill_query)


def reset_conversation() -> None:
    ss = st.session_state
    navigate_to("busca")
    ss.messages = []
    ss.pop("search_history", None)
    mode = inspect_gateway_status(mode_override=ss.mode_override).effective_mode
    ss.chat_state = ChatState(mode)
    ss.awaiting_agent = False
    ss.pending_user_text = ""
    ss.pending_budget = None
    ss.pending_profile = None
    ss.pending_profile_changed = False
    ss.pending_products = ()
    ss.pending_generation = None
    ss.selected_profile = "auto"
    ss.chat_error = None
    ss.search_result = None
    ss.last_user_query = None
    ss.sort_by = "score"
    ss.filters = {"min": None, "max": None}
    ss.filter_error = None
    ss.filter_nonce += 1
    ss.result_page = 1
    ss.ai_summary = None
    ss.rag_qa_result = None
    ss.cmp_result = None


def md(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def render_chrome_header(active_page: str) -> None:
    has_res = st.session_state.search_result is not None
    md(c.header(st.session_state.mode_label, active_page=active_page, has_results=has_res))


def render_mode_switcher() -> None:
    """Controle discreto no rodapé para alternar entre Mock/Demo e API Real."""
    ss = st.session_state
    status = inspect_gateway_status(mode_override=ss.mode_override)
    is_demo = status.effective_mode == "demo"
    exp_title = (
        "⚙ Catálogo de demonstração ativo"
        if is_demo
        else "⚙ Catálogo ao vivo conectado"
    )

    with st.container(key="painel_modo"):
        with st.expander(exp_title, expanded=False):
            can_switch_freely = status.default_mode in ("direct", "api") or bool(ss.admin_unlocked)

            if can_switch_freely and status.live_credentials_ready:
                live_code: GatewayMode = status.preferred_live_mode
                mode_choices: list[GatewayMode] = ["demo", live_code]
                labels = {
                    "demo": "Catálogo de demonstração (rápido e sem gastar limite diário)",
                    live_code: "Catálogo ao vivo (ofertas reais atualizadas na hora)",
                }
                curr: GatewayMode = "demo" if status.effective_mode == "demo" else live_code
                chosen = retro_selectbox(
                    "Fonte das ofertas nesta aba",
                    options=mode_choices,
                    index=mode_choices.index(curr),
                    format_func=lambda m: labels[m],
                    key="sel_modo_motor",
                )
                if chosen != curr:
                    ss.mode_override = chosen
                    st.rerun()
            elif status.default_mode == "demo" and status.live_credentials_ready and status.passcode_configured:
                md(
                    '<div class="mode-note">Você está navegando no <b>Catálogo de Demonstração</b>. '
                    "Se estiver apresentando o projeto, insira a senha da equipe para consultar ofertas reais ao vivo:</div>"
                )
                with st.form("form_admin_unlock", clear_on_submit=True):
                    u_col1, u_col2 = st.columns([3, 1.3], vertical_alignment="bottom", gap="small")
                    pwd = u_col1.text_input(
                        "Senha da equipe",
                        type="password",
                        placeholder="Digite a senha de apresentação",
                    )
                    unlock = u_col2.form_submit_button("Ativar ao vivo", use_container_width=True)
                if unlock:
                    if verify_admin_passcode(pwd):
                        ss.admin_unlocked = True
                        ss.admin_error = None
                        ss.mode_override = status.preferred_live_mode
                        st.rerun()
                    else:
                        ss.admin_error = "Senha incorreta."
                if ss.admin_error:
                    md(f'<div class="form-error">{ss.admin_error}</div>')
            else:
                md(
                    '<div class="mode-note">Você está navegando no <b>Catálogo de Demonstração</b> com produtos de exemplo '
                    "para explorar e testar livremente todas as funções do BuscaAI.</div>"
                )


def render_page_footer() -> None:
    render_mode_switcher()
    md(c.footer())


# ---------- Tela: Home ----------
def render_home() -> None:
    render_chrome_header("home")
    with st.container(key="home_portal"):
        col_left, col_stage, col_right = st.columns([1.08, 2.54, 1.22], gap="medium", vertical_alignment="center")
        with col_left:
            md(c.categories_box())
        with col_stage:
            with st.container(key="palco_home"):
                md(c.home_stage_top())
                with st.form("form_home_busca", clear_on_submit=True):
                    h_col_in, h_col_btn = st.columns([3.8, 1.15], vertical_alignment="bottom", gap="small")
                    home_query = h_col_in.text_input(
                        "O que você procura?",
                        placeholder="Ex.: notebook 16GB RAM até R$ 4.500 para programar",
                        label_visibility="collapsed",
                    )
                    home_sent = h_col_btn.form_submit_button("🔍 Buscar", use_container_width=True)
                md(c.home_stage_bottom())
        with col_right:
            md(c.why_use_box())

    if home_sent and home_query.strip():
        start_fresh_search(home_query.strip())
        st.rerun()

    render_page_footer()


# ---------- Tela: Como Funciona ----------
def render_how_it_works() -> None:
    render_chrome_header("como_funciona")
    md(c.how_it_works_page())
    render_page_footer()


# ---------- Workspace Unificado: Chat Contínuo (35%) + Produtos & SxS (65%) ----------
def render_assistant(
    *,
    compact: bool = False,
    search_resp: Any | None = None,
    applied_budget_brl: Decimal | None = None,
) -> Any:
    ss = st.session_state
    busy = bool(ss.awaiting_agent)
    container_key = "janela_assistente_lateral" if compact else "janela_assistente"

    with st.container(key=container_key):
        header_sub = None if compact else c.SLOGAN
        md(c.window_header("💬 Seu Chat Contínuo" if compact else "Assistente de Compras", header_sub))
        status_now = inspect_gateway_status(mode_override=ss.mode_override)
        is_live_mode = status_now.effective_mode in ("direct", "api")
        init_prog = (
            {"active_step": "prepare_intent_and_plan", "completed_steps": []}
            if (busy and is_live_mode)
            else None
        )
        chat_slot = st.empty()
        chat_slot.markdown(
            c.chat_log(ss.messages, typing=busy, live_progress=init_prog),
            unsafe_allow_html=True,
        )

        with st.form("form_busca", clear_on_submit=True):
            profile_codes = [code for code, _ in PROFILE_OPTIONS]
            profile_labels = {code: label for code, label in PROFILE_OPTIONS}
            current_idx = (
                profile_codes.index(ss.selected_profile)
                if ss.selected_profile in profile_codes
                else 0
            )
            if compact:
                chosen_profile = retro_selectbox(
                    "Perfil de prioridade",
                    options=profile_codes,
                    index=current_idx,
                    format_func=lambda code: profile_labels[code],
                    key="sel_perfil_lateral",
                    disabled=busy,
                )
                col_msg, col_btn = st.columns([2.9, 1.1], vertical_alignment="bottom", gap="small")
                text = col_msg.text_input(
                    "Mensagem",
                    placeholder="Ex.: até R$ 3.800, só novo, ou compare #1 e #2",
                    disabled=busy,
                )
                sent = col_btn.form_submit_button("Enviar", use_container_width=True, disabled=busy)
            else:
                col_prof, col_msg, col_btn = st.columns([1.8, 3.8, 1.0], vertical_alignment="bottom", gap="small")
                with col_prof:
                    chosen_profile = retro_selectbox(
                        "Perfil de prioridade",
                        options=profile_codes,
                        index=current_idx,
                        format_func=lambda code: profile_labels[code],
                        key="sel_perfil_busca",
                        disabled=busy,
                    )
                text = col_msg.text_input(
                    "Mensagem",
                    placeholder="Ex.: notebook 16GB RAM até R$ 4.500 para programar",
                    disabled=busy,
                )
                sent = col_btn.form_submit_button("Enviar", use_container_width=True, disabled=busy)

        if sent and text.strip():
            queue_user_message(text.strip(), profile_code=chosen_profile)
            st.rerun()

        shortcuts_slot = st.empty()
        show_shortcuts = not compact and (not ss.messages or (busy and len(ss.messages) == 1))
        if show_shortcuts:
            with shortcuts_slot.container():
                md('<div class="shortcut-label">Sugestões rápidas (1 clique):</div>')
                with st.container(key="atalhos_busca"):
                    q_cols = st.columns(len(QUICK_EXAMPLES), gap="small")
                    for idx, (label, sample_query) in enumerate(QUICK_EXAMPLES):
                        if q_cols[idx].button(
                            label,
                            key=f"quick_{idx}",
                            use_container_width=True,
                            disabled=busy,
                        ):
                            if not busy:
                                queue_user_message(sample_query, profile_code=chosen_profile)
                                st.rerun()
        else:
            shortcuts_slot.empty()

        if compact:
            with st.container(key="acoes_secundarias"):
                if st.button(
                    "« Nova busca limpa",
                    key="nova_busca",
                    use_container_width=True,
                    disabled=busy,
                ):
                    if not busy:
                        reset_conversation()
                        st.rerun()

        if compact and search_resp is not None:
            md(
                c.search_summary_box(
                    search_resp,
                    applied_budget_brl=applied_budget_brl,
                    last_user_query=ss.last_user_query,
                )
            )

    return chat_slot


def process_pending(*, chat_slot: Any | None = None) -> None:
    ss = st.session_state
    if not ss.awaiting_agent:
        return

    user_msg = ss.pending_user_text or (ss.messages[-1]["text"] if ss.messages else "")
    state = ss.chat_state
    turn = ss.turn_id

    status_now = inspect_gateway_status(mode_override=ss.mode_override)
    is_live_mode = status_now.effective_mode in ("direct", "api")
    seen_steps: list[str] = []

    def _on_step(step_code: str, label: str) -> None:
        if ss.chat_state is not state or ss.turn_id != turn:
            return
        if not seen_steps or seen_steps[-1] != step_code:
            seen_steps.append(step_code)
        if is_live_mode and chat_slot is not None:
            chat_slot.markdown(
                c.chat_log(
                    ss.messages,
                    typing=True,
                    live_progress={
                        "active_step": step_code,
                        "completed_steps": seen_steps[:-1],
                        "active_label": label,
                    },
                ),
                unsafe_allow_html=True,
            )

    reply = ask_agent(
        user_msg,
        budget_brl=ss.pending_budget,
        budget_changed=ss.pending_budget is not None,
        profile_id=ss.pending_profile,
        profile_changed=ss.pending_profile_changed,
        active_products=ss.pending_products,
        result_generation=ss.pending_generation,
        state=state,
        turn_id=turn,
        call_budget=RequestCallBudget(max_search_calls=0, max_get_item_calls=1),
        mode_override=ss.mode_override,
        on_step=_on_step,
    )
    if reply.kind == "ignored" or ss.chat_state is not state or ss.turn_id != turn:
        return
    ss.last_executed_steps = list(seen_steps)
    ss.awaiting_agent = False
    ss.pending_user_text = ""
    ss.pending_products = ()
    ss.mode_label = reply.mode_label
    ss.selected_profile = criterion_value(state.facts, "profile") or "auto"
    if not state.references_valid:
        ss.rag_qa_result = None
        ss.cmp_result = None

    if reply.kind == "results" and reply.payload is not None:
        ss.search_result = reply.payload
        ss.last_user_query = search_summary(state.facts, user_msg)
        ss.ai_summary = reply.ai_summary
        ss.rag_qa_result = None
        ss.cmp_result = None
        ss.filters = {"min": None, "max": None}
        ss.filter_error = None
        ss.result_page = 1
        results = reply.payload.search_results
        total_p = results.total_products if results else 0
        found_msg = "Encontrei uma opção." if total_p == 1 else f"Separei {total_p} opções para você comparar."
        if results and results.products:
            if reply.brand_released:
                found_msg += " Considerei outras marcas e mantive os demais critérios."
            if note := ram_evidence_note(results.products[0]):
                found_msg += f" Sobre a primeira opção, {note[0].lower()}{note[1:]}"
            if results.exchange_rate_info and results.exchange_rate_info.source != "bcb_ptax":
                found_msg += " Usei uma taxa de referência para o câmbio, sem confirmação da PTAX atual."
        ss.messages.append(
            {
                "role": "agent",
                "text": found_msg,
            }
        )
        navigate_to("resultados")
    else:
        if reply.kind == "no_results":
            ss.search_result = None
            ss.last_user_query = None
            ss.ai_summary = None
            navigate_to("busca")
        ss.messages.append(
            {
                "role": "agent",
                "text": reply.text or "Não foi possível concluir a busca no momento.",
            }
        )
    st.rerun()


# ---------- Utilitários e Painéis de Resultados ----------
def extract_search_response(payload: Any) -> Any:
    if payload is None:
        return None
    sr = getattr(payload, "search_results", payload)
    return sr if hasattr(sr, "products") else None


def apply_price_filter(groups: list[Any], flt: dict[str, Decimal | None]) -> list[Any]:
    lo, hi = flt.get("min"), flt.get("max")
    if lo is None and hi is None:
        return groups
    filtered_groups: list[Any] = []
    for grp in groups:
        price = c.effective_group_price_brl(grp)
        if price is None:
            continue
        if (lo is None or price >= lo) and (hi is None or price <= hi):
            filtered_groups.append(grp)
    return filtered_groups


def apply_sorting(groups: list[Any], sort_key: str) -> list[Any]:
    if sort_key == "price_asc":
        return sorted(
            groups,
            key=lambda g: (
                c.effective_group_price_brl(g) is None,
                c.effective_group_price_brl(g) or Decimal("999999999"),
            ),
        )
    if sort_key == "seller_desc":
        return sorted(
            groups,
            key=lambda g: (c.effective_seller_pct(g), float(g.score_breakdown.final_score)),
            reverse=True,
        )
    return list(groups)


def go_page(number: int) -> None:
    st.session_state.result_page = number


def ordered_products(search_response: Any) -> list[Any]:
    ss = st.session_state
    return apply_sorting(apply_price_filter(list(search_response.products), ss.filters), ss.sort_by)


def render_sort_and_price_toolbar() -> None:
    """Barra compacta de ordenação rápida e faixa de preço ao vivo acima dos cards."""
    ss = st.session_state

    with st.container(key="barra_resultados_topo"):
        md(c.window_header("⭐ Ordenação Rápida & Filtro de Preço"))
        t_col_sort, t_col_price = st.columns([1.45, 2.35], vertical_alignment="bottom", gap="medium")

        with t_col_sort:
            sort_codes = [code for code, _ in SORT_OPTIONS]
            sort_labels = {code: label for code, label in SORT_OPTIONS}
            sort_idx = sort_codes.index(ss.sort_by) if ss.sort_by in sort_codes else 0
            chosen_sort = retro_selectbox(
                "Ordenar resultados",
                options=sort_codes,
                index=sort_idx,
                format_func=lambda code: sort_labels[code],
                key="sel_ordenar",
            )
            if chosen_sort != ss.sort_by:
                ss.sort_by = chosen_sort
                ss.result_page = 1
                st.rerun()

        with t_col_price:
            with st.form("form_filtros"):
                p_col1, p_col2, p_col3, p_col4 = st.columns([1.1, 1.1, 0.9, 0.85], vertical_alignment="bottom", gap="small")
                lo_text = p_col1.text_input("Mín. (R$)", placeholder="1.000", key=f"f_min_{ss.filter_nonce}")
                hi_text = p_col2.text_input("Máx. (R$)", placeholder="4.500", key=f"f_max_{ss.filter_nonce}")
                apply = p_col3.form_submit_button("Filtrar", use_container_width=True)
                clear = p_col4.form_submit_button("Limpar", use_container_width=True)

        if clear:
            ss.filters = {"min": None, "max": None}
            ss.filter_error = None
            ss.filter_nonce += 1
            ss.result_page = 1
            st.rerun()
        if apply:
            try:
                lo, hi = parse_price(lo_text), parse_price(hi_text)
            except ValueError:
                ss.filter_error = "Informe apenas números (ex.: 2500)."
            else:
                if lo is not None and hi is not None and lo > hi:
                    ss.filter_error = "Mínimo maior que o máximo."
                else:
                    ss.filters = {"min": lo, "max": hi}
                    ss.filter_error = None
                    ss.result_page = 1
        if ss.filter_error:
            md(f'<div class="form-error">{ss.filter_error}</div>')


def render_pagination(page: int, total_pages: int, start: int, end: int, count: int) -> None:
    if total_pages <= 1 and count <= PAGE_SIZE:
        with st.container(key="paginacao"):
            md(c.page_info(start, end, count))
        return

    first = max(1, min(page - 2, total_pages - 4))
    numbers = list(range(first, min(total_pages, first + 4) + 1))

    with st.container(key="paginacao"):
        cols = st.columns([3.2, 1.8] + [0.9] * len(numbers) + [1.8], vertical_alignment="center", gap="small")
        with cols[0]:
            md(c.page_info(start, end, count))
        cols[1].button(
            "« Ant.",
            key="pg_prev",
            disabled=page <= 1,
            on_click=go_page,
            args=(page - 1,),
            use_container_width=True,
        )
        for col, number in zip(cols[2:], numbers):
            col.button(
                str(number),
                key="pg_atual" if number == page else f"pg_{number}",
                disabled=number == page,
                on_click=go_page,
                args=(number,),
                use_container_width=True,
            )
        cols[-1].button(
            "Próx. »",
            key="pg_next",
            disabled=page >= total_pages,
            on_click=go_page,
            args=(page + 1,),
            use_container_width=True,
        )


def render_results_window(
    search_resp: Any,
    visible_groups: list[Any],
    *,
    applied_budget_brl: Decimal | None = None,
) -> None:
    ss = st.session_state
    count = len(visible_groups)
    total_pages = max(1, math.ceil(count / PAGE_SIZE))
    page = min(max(1, ss.result_page), total_pages)
    ss.result_page = page

    offset = (page - 1) * PAGE_SIZE
    chunk = visible_groups[offset : offset + PAGE_SIZE]
    total_offers = sum(len(getattr(g, "offers", ())) for g in visible_groups)

    valid_prices = [p for p in (c.effective_group_price_brl(g) for g in visible_groups) if p is not None]
    min_brl = min(valid_prices) if valid_prices else None

    with st.container(key="janela_resultados"):
        md(
            c.results_panel(
                chunk,
                count=count,
                total_offers=total_offers,
                filtered=any(v is not None for v in ss.filters.values()),
                relaxations=list(getattr(search_resp, "relaxations", ())),
                min_price_brl=min_brl,
                first_index=offset,
                all_groups=visible_groups,
                user_query=ss.last_user_query,
                applied_budget_brl=applied_budget_brl,
                ai_summary=ss.ai_summary,
            )
        )
        render_pagination(page, total_pages, offset + 1 if count else 0, offset + len(chunk), count)


def render_product_advisor_tools(visible_groups: list[Any]) -> None:
    """Painel limpo para Tira-Dúvidas Técnico (RAG) e Comparação Lado a Lado sem poluir os cards."""
    if not visible_groups:
        return
    ss = st.session_state
    indices = list(range(len(visible_groups)))

    def _fmt_opt(i: int) -> str:
        title = str(getattr(visible_groups[i], "canonical_title", f"Produto {i + 1}"))
        short = title if len(title) <= 58 else title[:55].rsplit(" ", 1)[0] + "..."
        return f"#{i + 1} — {short}"

    with st.container(key="painel_consultor"):
        md(
            c.window_header(
                "Tira-Dúvidas do Produto & Comparador",
                "Respostas fiéis à ficha oficial do anúncio",
            )
        )
        md(
            '<div class="advisor-note">Ficou com dúvida sobre compatibilidade, upgrade, bateria ou frete de algum item? '
            "Selecione abaixo para consultar apenas os dados oficiais do anúncio (sem respostas inventadas):</div>"
        )
        with st.form("form_rag_produto", clear_on_submit=False):
            r_col_sel, r_col_q, r_col_btn = st.columns([1.9, 2.8, 1.0], vertical_alignment="bottom", gap="small")
            with r_col_sel:
                chosen_idx = retro_selectbox(
                    "Produto para tirar dúvida",
                    options=indices,
                    format_func=_fmt_opt,
                    key="sel_rag_prod",
                )
            rag_q = r_col_q.text_input(
                "Sua dúvida sobre este item",
                placeholder="Ex.: permite upgrade de SSD M.2? A bateria é removível?",
            )
            rag_sent = r_col_btn.form_submit_button("Perguntar", use_container_width=True)

        if rag_sent and rag_q.strip():
            state = ss.chat_state
            generation = state.generation
            rag_live = inspect_gateway_status(mode_override=ss.mode_override).effective_mode in ("direct", "api")
            rag_slot = st.empty() if rag_live else None
            rag_seen: list[str] = []

            def _on_rag_step(step_code: str, label: str) -> None:
                if not rag_seen or rag_seen[-1] != step_code:
                    rag_seen.append(step_code)
                if rag_slot is not None:
                    rag_slot.markdown(
                        f'<div class="rag-live-slot">{c.live_step_progress_html(step_code, rag_seen[:-1], active_label=label)}</div>',
                        unsafe_allow_html=True,
                    )

            qa_res = ask_product_rag_gateway(
                rag_q.strip(),
                visible_groups[chosen_idx],
                mode_override=ss.mode_override,
                on_step=_on_rag_step,
                details=state.details,
                call_budget=RequestCallBudget(max_search_calls=0, max_get_item_calls=1),
            )
            if rag_slot is not None:
                rag_slot.empty()
            if ss.chat_state is state and state.generation == generation:
                ss.rag_qa_result = {
                    "product_title": qa_res.product_title,
                    "question": qa_res.question,
                    "answer": qa_res.answer,
                    "grounded": qa_res.grounded_in_evidence,
                }

        if ss.rag_qa_result:
            md(
                c.rag_answer_box(
                    product_title=ss.rag_qa_result["product_title"],
                    question=ss.rag_qa_result["question"],
                    answer=ss.rag_qa_result["answer"],
                    grounded=bool(ss.rag_qa_result["grounded"]),
                )
            )

        if len(visible_groups) == 1:
            md(
                '<div class="cmp-warn-box"><b>⚖ Comparador Lado a Lado:</b> há apenas 1 produto aprovado nesta busca '
                "— amplie o orçamento ou os filtros para comparar dois itens diferentes.</div>"
            )
        elif len(visible_groups) >= 2:
            with st.form("form_comparar_produtos"):
                c_col_a, c_col_b, c_col_btn = st.columns([2.1, 2.1, 1.0], vertical_alignment="bottom", gap="small")
                with c_col_a:
                    idx_a = retro_selectbox(
                        "Comparar opção A",
                        options=indices,
                        index=0,
                        format_func=_fmt_opt,
                        key="cmp_a",
                    )
                with c_col_b:
                    idx_b = retro_selectbox(
                        "com opção B",
                        options=indices,
                        index=1 if len(indices) > 1 else 0,
                        format_func=_fmt_opt,
                        key="cmp_b",
                    )
                cmp_sent = c_col_btn.form_submit_button("⚖ Comparar", use_container_width=True)

            if cmp_sent:
                if idx_a == idx_b:
                    ss.cmp_result = {"same_label": _fmt_opt(idx_a)}
                else:
                    ss.cmp_result = {"idx_a": idx_a, "idx_b": idx_b}

            if isinstance(ss.cmp_result, str) and ss.cmp_result:
                md(c.same_product_warning_box())
            elif isinstance(ss.cmp_result, dict):
                if "same_label" in ss.cmp_result or "error" in ss.cmp_result:
                    md(c.same_product_warning_box(ss.cmp_result.get("same_label")))
                else:
                    ia = int(ss.cmp_result.get("idx_a", 0))
                    ib = int(ss.cmp_result.get("idx_b", 1))
                    if 0 <= ia < len(visible_groups) and 0 <= ib < len(visible_groups):
                        if ia == ib:
                            md(c.same_product_warning_box(_fmt_opt(ia)))
                        else:
                            md(c.sxs_product_comparison(visible_groups[ia], visible_groups[ib]))


def render_workspace() -> None:
    """Tela unificada: Chat central antes da 1ª busca; Split-View 35% Chat + 65% Produtos quando há resultados."""
    chat_payload = st.session_state.search_result
    search_resp = extract_search_response(chat_payload)

    if search_resp is None:
        render_chrome_header("busca")
        active_slot = render_assistant(compact=False)
        render_page_footer()
        process_pending(chat_slot=active_slot)
        return

    render_chrome_header("resultados")
    applied_budget: Decimal | None = None
    ctx = getattr(chat_payload, "conversation_context", None)
    if ctx is not None:
        applied_budget = getattr(ctx, "applied_budget_brl", None)

    # Coluna da esquerda (~35%) = Chat contínuo | Coluna da direita (~65%) = Produtos + Ordenação + Preço + SxS
    col_chat, col_products = st.columns([1.35, 2.50], gap="medium")
    with col_chat:
        active_slot = render_assistant(
            compact=True,
            search_resp=search_resp,
            applied_budget_brl=applied_budget,
        )
    with col_products:
        if st.session_state.chat_state.results_stale:
            st.info("Resultados da busca anterior. Os números ficam indisponíveis até uma nova busca.")
        render_sort_and_price_toolbar()
        sorted_groups = ordered_products(search_resp)
        render_results_window(search_resp, sorted_groups, applied_budget_brl=applied_budget)
        if st.session_state.chat_state.references_valid:
            render_product_advisor_tools(sorted_groups)

    render_page_footer()
    process_pending(chat_slot=active_slot)


# ---------- Roteamento ----------
init_state()
md(f"<style>{GLOBAL_CSS}</style>")

PAGES = {
    "home": render_home,
    "como_funciona": render_how_it_works,
    "busca": render_workspace,
    "resultados": render_workspace,
}
PAGES[st.session_state.page]()
