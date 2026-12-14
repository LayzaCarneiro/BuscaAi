"""Componente HTML/CSS/JS de seletor (combobox) no estilo Web 1.0 para o BuscaAI.

Utiliza exclusivamente o esquema de cores e o relevo 3D definidos em ``styles.py``:
- Fundo do campo/lista: ``#FDFCF7`` (``--input-bg``) / foco ``#FFFFFF``
- Botão da seta em relevo: ``#F6F4EA`` (``--panel``) / hover ``#E2E5FF``
- Bordas 3D chanfradas: ``#76766B`` e ``#FFFFFF``
- Destaque primário/rótulo/seta: ``#00008B`` (``--navy``)
- Opção selecionada: ``#D9DDFF`` com texto ``#00008B``
- Sombra sólida clássica do menu: ``#9A988B`` (``--shadow``)
- Divisória pontilhada das opções: ``#D5D3C5``
- Texto padrão: ``#111111`` / desabilitado: ``#6E6E64`` em ``#ECEAE0``
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any, Literal, TypeVar

import streamlit as st

T = TypeVar("T")

COMPONENT_NAME = "buscai_retro_select"

RETRO_SELECT_HTML = """
<div class="rs-root">
  <label class="rs-label" hidden></label>
  <button
    type="button"
    class="rs-trigger"
    role="combobox"
    aria-haspopup="listbox"
    aria-expanded="false"
  >
    <span class="rs-value"><span class="rs-value-text"></span></span>
    <span class="rs-arrow" aria-hidden="true">
      <svg viewBox="0 0 9 6" width="9" height="6" shape-rendering="crispEdges">
        <polygon points="0,0 9,0 4.5,6" fill="currentColor"></polygon>
      </svg>
    </span>
  </button>
</div>
"""

RETRO_SELECT_CSS = """
:host {
  display: block;
  width: 100%;
  box-sizing: border-box;
  color-scheme: light;
}

.rs-root {
  display: flex;
  flex-direction: column;
  width: 100%;
  box-sizing: border-box;
  font-family: Tahoma, Verdana, Geneva, sans-serif;
}

.rs-label {
  display: flex;
  align-items: flex-end;
  min-height: 22px;
  font-family: Tahoma, Verdana, Geneva, sans-serif;
  font-size: 12px;
  font-weight: 700;
  line-height: 1.35;
  color: #00008B;
  margin: 0 0 4px 0;
  cursor: pointer;
  user-select: none;
}

.rs-label[hidden] {
  display: none;
}

.rs-trigger {
  display: flex;
  align-items: stretch;
  justify-content: space-between;
  width: 100%;
  height: 40px;
  min-height: 40px;
  padding: 0;
  margin: 0;
  box-sizing: border-box;
  background-color: #FDFCF7;
  color: #111111;
  border-radius: 0;
  border: 2px solid;
  border-color: #76766B #FFFFFF #FFFFFF #76766B;
  font-family: Tahoma, Verdana, Geneva, sans-serif;
  font-size: 13px;
  font-weight: 400;
  line-height: 1.25;
  text-align: left;
  cursor: pointer;
  appearance: none;
  -webkit-appearance: none;
  box-shadow: none;
}

.rs-trigger:hover:not(:disabled) {
  background-color: #FFFFFF;
}

.rs-trigger:focus,
.rs-trigger:focus-visible,
.rs-trigger.is-open {
  outline: 1px solid #00008B;
  outline-offset: 0;
  background-color: #FFFFFF;
}

.rs-value {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  align-items: center;
  padding: 0 9px;
  overflow: hidden;
  color: #111111;
}

.rs-value-text {
  display: block;
  width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rs-trigger:focus-visible .rs-value {
  outline: 1px dotted #00008B;
  outline-offset: -3px;
}

.rs-arrow {
  flex: 0 0 26px;
  width: 26px;
  margin: 1px;
  display: flex;
  align-items: center;
  justify-content: center;
  box-sizing: border-box;
  background-color: #F6F4EA;
  color: #00008B;
  border: 2px solid;
  border-color: #FFFFFF #76766B #76766B #FFFFFF;
}

.rs-trigger:hover:not(:disabled) .rs-arrow {
  background-color: #E2E5FF;
}

.rs-trigger:active:not(:disabled) .rs-arrow,
.rs-trigger.is-open .rs-arrow {
  background-color: #E2E5FF;
  border-color: #76766B #FFFFFF #FFFFFF #76766B;
}

.rs-trigger:disabled {
  background-color: #ECEAE0;
  color: #6E6E64;
  border-color: #7A7A70 #D8D7CE #D8D7CE #7A7A70;
  cursor: not-allowed;
}

.rs-trigger:disabled .rs-value {
  color: #6E6E64;
}

.rs-trigger:disabled .rs-arrow {
  background-color: #ECEAE0;
  color: #6E6E64;
  border-color: #D8D7CE #7A7A70 #7A7A70 #D8D7CE;
}
"""

RETRO_SELECT_PORTAL_CSS = """
.buscai-rs-menu {
  position: fixed;
  z-index: 2147483000;
  box-sizing: border-box;
  margin: 0;
  padding: 1px;
  list-style: none;
  background-color: #FDFCF7;
  color: #111111;
  border: 1px solid #00008B;
  border-radius: 0;
  box-shadow: 3px 3px 0 #9A988B;
  max-height: 236px;
  overflow-y: auto;
  scrollbar-width: thin;
  scrollbar-color: #9A988B #EAE8DC;
  font-family: Tahoma, Verdana, Geneva, sans-serif;
  font-size: 13px;
  color-scheme: light;
}

.buscai-rs-option {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 10px;
  background-color: #FDFCF7;
  color: #111111;
  border-bottom: 1px dotted #D5D3C5;
  line-height: 1.3;
  cursor: pointer;
  user-select: none;
}

.buscai-rs-option:last-child {
  border-bottom: 0;
}

.buscai-rs-option.is-selected {
  background-color: #D9DDFF;
  color: #00008B;
  font-weight: 700;
}

.buscai-rs-option.is-highlighted,
.buscai-rs-option:hover {
  background-color: #00008B;
  color: #FFFFFF;
  font-weight: 700;
}

.buscai-rs-mark {
  flex: 0 0 11px;
  width: 11px;
  font-size: 10px;
  line-height: 1;
  text-align: center;
}

.buscai-rs-opt-text {
  flex: 1 1 auto;
  min-width: 0;
  overflow-wrap: anywhere;
}
"""

RETRO_SELECT_JS = f"""
const PORTAL_STYLE_ID = "buscai-retro-select-portal-style";
const PORTAL_CSS = {RETRO_SELECT_PORTAL_CSS!r};

function ensurePortalStyles() {{
  if (document.getElementById(PORTAL_STYLE_ID)) return;
  const styleEl = document.createElement("style");
  styleEl.id = PORTAL_STYLE_ID;
  styleEl.textContent = PORTAL_CSS;
  document.head.appendChild(styleEl);
}}

export default function(component) {{
  const {{ data, parentElement, setStateValue }} = component;
  if (!data || !parentElement) return;

  ensurePortalStyles();

  const labelEl = parentElement.querySelector(".rs-label");
  const trigger = parentElement.querySelector(".rs-trigger");
  const valueEl = parentElement.querySelector(".rs-value-text");
  if (!labelEl || !trigger || !valueEl) return;

  const options = Array.isArray(data.options) ? data.options : [];
  const disabled = Boolean(data.disabled) || options.length === 0;
  const labelText = typeof data.label === "string" ? data.label : "";
  const ariaLabel = typeof data.ariaLabel === "string" ? data.ariaLabel : labelText;
  let currentId = typeof data.selected === "string" ? data.selected : (options[0]?.id ?? "");

  if (labelText) {{
    labelEl.hidden = false;
    labelEl.textContent = labelText;
  }} else {{
    labelEl.hidden = true;
    labelEl.textContent = "";
  }}

  trigger.disabled = disabled;
  if (ariaLabel) {{
    trigger.setAttribute("aria-label", ariaLabel);
  }}

  function findIndexById(id) {{
    const idx = options.findIndex((o) => o.id === id);
    return idx >= 0 ? idx : 0;
  }}

  function renderSelectedText() {{
    const idx = findIndexById(currentId);
    const currentOpt = options[idx];
    valueEl.textContent = currentOpt ? String(currentOpt.label) : "";
    valueEl.title = currentOpt ? String(currentOpt.label) : "";
  }}

  renderSelectedText();

  let isOpen = false;
  let menuEl = null;
  let highlightedIndex = findIndexById(currentId);
  const listboxId = "buscai-rs-lb-" + Math.random().toString(36).slice(2, 10);

  function positionMenu() {{
    if (!menuEl) return;
    const rect = trigger.getBoundingClientRect();
    const viewportW = window.innerWidth || document.documentElement.clientWidth || 1024;
    const viewportH = window.innerHeight || document.documentElement.clientHeight || 768;

    const width = Math.min(Math.max(rect.width, 120), viewportW - 16);
    const left = Math.max(8, Math.min(rect.left, viewportW - width - 8));

    menuEl.style.width = `${{Math.round(width)}}px`;
    menuEl.style.left = `${{Math.round(left)}}px`;

    const spaceBelow = viewportH - rect.bottom - 8;
    const spaceAbove = rect.top - 8;
    const naturalHeight = Math.min(menuEl.scrollHeight + 4, 236);

    if (spaceBelow < Math.min(naturalHeight, 160) && spaceAbove > spaceBelow) {{
      const maxH = Math.max(80, Math.min(236, spaceAbove));
      menuEl.style.maxHeight = `${{Math.round(maxH)}}px`;
      const actualH = Math.min(menuEl.scrollHeight + 4, maxH);
      menuEl.style.top = `${{Math.round(Math.max(8, rect.top - actualH + 1))}}px`;
    }} else {{
      const maxH = Math.max(80, Math.min(236, spaceBelow));
      menuEl.style.maxHeight = `${{Math.round(maxH)}}px`;
      menuEl.style.top = `${{Math.round(rect.bottom - 1)}}px`;
    }}
  }}

  function updateHighlight(nextIndex) {{
    if (!menuEl || options.length === 0) return;
    highlightedIndex = ((nextIndex % options.length) + options.length) % options.length;
    const items = menuEl.querySelectorAll(".buscai-rs-option");
    items.forEach((item, idx) => {{
      if (idx === highlightedIndex) {{
        item.classList.add("is-highlighted");
        item.scrollIntoView({{ block: "nearest" }});
      }} else {{
        item.classList.remove("is-highlighted");
      }}
    }});
  }}

  function closeMenu() {{
    if (!isOpen) return;
    isOpen = false;
    trigger.classList.remove("is-open");
    trigger.setAttribute("aria-expanded", "false");
    trigger.removeAttribute("aria-controls");
    if (menuEl && menuEl.parentNode) {{
      menuEl.parentNode.removeChild(menuEl);
    }}
    menuEl = null;
    document.removeEventListener("pointerdown", onDocPointerDown, true);
    window.removeEventListener("resize", onWindowChange);
    window.removeEventListener("scroll", onWindowScroll, true);
  }}

  function commitSelection(index) {{
    const chosen = options[index];
    if (!chosen) {{
      closeMenu();
      return;
    }}
    const changed = chosen.id !== currentId;
    currentId = chosen.id;
    renderSelectedText();
    closeMenu();
    trigger.focus();
    if (changed) {{
      setStateValue("value", chosen.id);
    }}
  }}

  function onDocPointerDown(event) {{
    const path = typeof event.composedPath === "function" ? event.composedPath() : [];
    if (path.includes(trigger) || path.includes(labelEl) || (menuEl && path.includes(menuEl))) {{
      return;
    }}
    closeMenu();
  }}

  function onWindowChange() {{
    if (isOpen) positionMenu();
  }}

  function onWindowScroll(event) {{
    if (!isOpen) return;
    if (menuEl && event.target === menuEl) return;
    positionMenu();
  }}

  function openMenu() {{
    if (disabled || isOpen) return;
    isOpen = true;
    highlightedIndex = findIndexById(currentId);

    const ul = document.createElement("ul");
    ul.id = listboxId;
    ul.className = "buscai-rs-menu";
    ul.setAttribute("role", "listbox");
    if (ariaLabel) {{
      ul.setAttribute("aria-label", ariaLabel);
    }}

    options.forEach((opt, idx) => {{
      const li = document.createElement("li");
      li.className = "buscai-rs-option";
      li.setAttribute("role", "option");
      const isSelected = opt.id === currentId;
      li.setAttribute("aria-selected", isSelected ? "true" : "false");
      if (isSelected) {{
        li.classList.add("is-selected");
      }}
      if (idx === highlightedIndex) {{
        li.classList.add("is-highlighted");
      }}

      const mark = document.createElement("span");
      mark.className = "buscai-rs-mark";
      mark.textContent = isSelected ? "►" : "";

      const text = document.createElement("span");
      text.className = "buscai-rs-opt-text";
      text.textContent = String(opt.label);

      li.appendChild(mark);
      li.appendChild(text);

      li.addEventListener("mouseenter", () => {{
        highlightedIndex = idx;
        const siblings = ul.querySelectorAll(".buscai-rs-option");
        siblings.forEach((el, i) => el.classList.toggle("is-highlighted", i === idx));
      }});

      li.addEventListener("pointerdown", (e) => {{
        e.preventDefault();
        e.stopPropagation();
        commitSelection(idx);
      }});

      ul.appendChild(li);
    }});

    document.body.appendChild(ul);
    menuEl = ul;

    trigger.classList.add("is-open");
    trigger.setAttribute("aria-expanded", "true");
    trigger.setAttribute("aria-controls", listboxId);

    positionMenu();
    const activeItem = ul.querySelector(".is-highlighted");
    if (activeItem) {{
      activeItem.scrollIntoView({{ block: "nearest" }});
    }}

    document.addEventListener("pointerdown", onDocPointerDown, true);
    window.addEventListener("resize", onWindowChange);
    window.addEventListener("scroll", onWindowScroll, true);
  }}

  function onLabelClick() {{
    if (disabled) return;
    trigger.focus();
    if (isOpen) {{
      closeMenu();
    }} else {{
      openMenu();
    }}
  }}

  function onTriggerClick(event) {{
    event.preventDefault();
    if (disabled) return;
    if (isOpen) {{
      closeMenu();
    }} else {{
      openMenu();
    }}
  }}

  function onTriggerKeyDown(event) {{
    if (disabled) return;
    if (event.key === "ArrowDown") {{
      event.preventDefault();
      if (!isOpen) {{
        openMenu();
      }} else {{
        updateHighlight(highlightedIndex + 1);
      }}
    }} else if (event.key === "ArrowUp") {{
      event.preventDefault();
      if (!isOpen) {{
        openMenu();
      }} else {{
        updateHighlight(highlightedIndex - 1);
      }}
    }} else if (event.key === "Home" && isOpen) {{
      event.preventDefault();
      updateHighlight(0);
    }} else if (event.key === "End" && isOpen) {{
      event.preventDefault();
      updateHighlight(options.length - 1);
    }} else if (event.key === "Enter" || event.key === " ") {{
      event.preventDefault();
      if (!isOpen) {{
        openMenu();
      }} else {{
        commitSelection(highlightedIndex);
      }}
    }} else if (event.key === "Escape") {{
      if (isOpen) {{
        event.preventDefault();
        closeMenu();
      }}
    }} else if (event.key === "Tab") {{
      closeMenu();
    }}
  }}

  labelEl.addEventListener("click", onLabelClick);
  trigger.addEventListener("click", onTriggerClick);
  trigger.addEventListener("keydown", onTriggerKeyDown);

  return () => {{
    closeMenu();
    labelEl.removeEventListener("click", onLabelClick);
    trigger.removeEventListener("click", onTriggerClick);
    trigger.removeEventListener("keydown", onTriggerKeyDown);
  }};
}}
"""

_RETRO_SELECT_COMPONENT: Any = None


def _get_retro_select_component() -> Any:
    """Registra (uma única vez) e retorna o renderer do componente Streamlit v2."""
    global _RETRO_SELECT_COMPONENT
    if _RETRO_SELECT_COMPONENT is None and hasattr(st.components, "v2"):
        _RETRO_SELECT_COMPONENT = st.components.v2.component(
            COMPONENT_NAME,
            html=RETRO_SELECT_HTML,
            css=RETRO_SELECT_CSS,
            js=RETRO_SELECT_JS,
            isolate_styles=True,
        )
    return _RETRO_SELECT_COMPONENT


def _build_option_ids(option_list: list[T]) -> list[str]:
    """Gera identificadores de string estáveis para cada opção."""
    raw_ids = [str(opt) for opt in option_list]
    if len(set(raw_ids)) == len(raw_ids) and all(raw_ids):
        return raw_ids
    return [str(idx) for idx in range(len(option_list))]


def _read_existing_selection(key: str, valid_ids: set[str]) -> str | None:
    """Lê a seleção atual do componente em ``st.session_state``, se ainda válida."""
    existing = st.session_state.get(key)
    if isinstance(existing, dict):
        raw = existing.get("value")
        if isinstance(raw, str) and raw in valid_ids:
            return raw
    elif isinstance(existing, str) and existing in valid_ids:
        return existing
    return None


def retro_selectbox(
    label: str,
    options: Sequence[T],
    *,
    index: int = 0,
    format_func: Callable[[Any], str] = str,
    key: str,
    disabled: bool = False,
    label_visibility: Literal["visible", "collapsed"] = "visible",
) -> T:
    """Renderiza um seletor HTML customizado no estilo Web 1.0 usando a paleta do BuscaAI.

    Mantém API compatível com ``st.selectbox`` (retorna o objeto original de ``options``)
    e degrada graciosamente para ``st.selectbox`` se o runtime não possuir ``st.components.v2``.
    """
    option_list = list(options)
    if not option_list:
        raise ValueError("retro_selectbox requer ao menos uma opção em 'options'.")

    safe_index = min(max(0, int(index)), len(option_list) - 1)
    component_fn = _get_retro_select_component()
    if component_fn is None:
        return st.selectbox(
            label,
            options=option_list,
            index=safe_index,
            format_func=format_func,
            key=key,
            disabled=disabled,
            label_visibility=label_visibility,
        )

    option_ids = _build_option_ids(option_list)
    id_to_option = dict(zip(option_ids, option_list))
    valid_ids = set(option_ids)
    default_id = option_ids[safe_index]
    active_id = _read_existing_selection(key, valid_ids) or default_id

    payload = {
        "label": label if label_visibility == "visible" else "",
        "ariaLabel": label,
        "options": [
            {"id": oid, "label": str(format_func(opt))}
            for oid, opt in zip(option_ids, option_list)
        ],
        "selected": active_id,
        "disabled": bool(disabled),
    }

    result = component_fn(
        key=key,
        data=payload,
        default={"value": default_id},
        width="stretch",
        height="content",
        on_value_change=lambda: None,
    )

    chosen_id = getattr(result, "value", None)
    if isinstance(chosen_id, str) and chosen_id in id_to_option:
        return id_to_option[chosen_id]
    return id_to_option[active_id]
