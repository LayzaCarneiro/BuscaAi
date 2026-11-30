"""CSS global do BuscaAI — estética Web 1.0 anos 2000 limpa, clara e legível."""

GLOBAL_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Press+Start+2P&display=swap');

:root {
  --bg: #EAE8DC;
  --panel: #F6F4EA;
  --input-bg: #FDFCF7;
  --navy: #00008B;
  --blue: #0000B8;
  --note: #FBF9D4;
  --ok: #166E16;
  --warn: #A81818;
  --amber: #7A5200;
  --border: #7A7A6E;
  --shadow: #9A988B;
  --pixel: 'Press Start 2P', 'Courier New', monospace;
  --body: Tahoma, Verdana, Geneva, sans-serif;
  --chrome: 158px;
}

/* ---------- Remove o chrome padrão do Streamlit ---------- */
[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"],
[data-testid="stStatusWidget"], [data-testid="stSidebar"], [data-testid="collapsedControl"],
[data-testid="stSidebarCollapsedControl"], #MainMenu, footer {
  display: none !important;
}
div[data-testid="stElementContainer"]:has(> style),
div.element-container:has(> style) { display: none !important; }
[data-testid="InputInstructions"] { display: none !important; }

html { color-scheme: light !important; }
html, body, .stApp, [data-testid="stAppViewContainer"] {
  background: var(--bg) !important;
  font-family: var(--body);
  color: #111 !important;
}
[data-testid="stMain"], section.main { overflow-x: hidden; }
[data-testid="stMainBlockContainer"], .block-container {
  max-width: 1180px !important;
  padding: 0 22px 0 !important;
}
[data-testid="stVerticalBlock"] { gap: 0.45rem; }

[data-testid="stElementContainer"], div.element-container,
[data-testid="stMarkdown"], [data-testid="stMarkdownContainer"] {
  margin-bottom: 0 !important;
}

[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .footer-block),
[data-testid="stVerticalBlock"]:has(> div.element-container .footer-block) {
  min-height: 100vh;
  gap: 0;
}
[data-testid="stElementContainer"]:has(.footer-block),
div.element-container:has(.footer-block) { margin-top: auto; }

/* ---------- Inputs e Selectbox / Dropdown em tom claro (Web 1.0) ---------- */
[data-testid="stWidgetLabel"] p {
  font-family: var(--body) !important;
  font-size: 12px !important;
  font-weight: 700 !important;
  color: var(--navy) !important;
  margin-bottom: 2px !important;
}

[data-testid="stTextInputRootElement"] {
  background: var(--input-bg) !important;
  border-radius: 0 !important;
  border: 2px solid !important;
  border-color: #76766B #FFFFFF #FFFFFF #76766B !important;
  box-shadow: none !important;
}
[data-testid="stTextInputRootElement"]:focus-within {
  outline: 1px solid var(--navy);
  background: #FFFFFF !important;
}
[data-baseweb="input"], [data-baseweb="base-input"] {
  background: transparent !important;
  border: 0 !important;
  border-radius: 0 !important;
}
[data-testid="stTextInputRootElement"] input {
  font-family: var(--body) !important;
  font-size: 14px !important;
  color: #111 !important;
  -webkit-text-fill-color: #111 !important;
  caret-color: #111 !important;
  background: transparent !important;
  min-height: 36px;
  padding: 5px 10px !important;
}
[data-testid="stTextInputRootElement"] input::placeholder {
  color: #6E6E64 !important;
  -webkit-text-fill-color: #6E6E64 !important;
  opacity: 1;
}

/* Selectbox fechado (tom claro #FDFCF7) */
[data-testid="stSelectbox"] [data-baseweb="select"],
[data-testid="stSelectbox"] [data-baseweb="select"] > div {
  background-color: var(--input-bg) !important;
  color: #111 !important;
  border-radius: 0 !important;
  border: 2px solid !important;
  border-color: #76766B #FFFFFF #FFFFFF #76766B !important;
  box-shadow: none !important;
  min-height: 38px !important;
  cursor: pointer;
}
[data-testid="stSelectbox"] [data-baseweb="select"] > div > div,
[data-testid="stSelectbox"] [data-baseweb="select"] span,
[data-testid="stSelectbox"] [data-baseweb="select"] div {
  background-color: transparent !important;
  color: #111 !important;
  -webkit-text-fill-color: #111 !important;
  font-family: var(--body) !important;
  font-size: 13px !important;
}
[data-testid="stSelectbox"] [data-baseweb="select"] svg {
  fill: var(--navy) !important;
  color: var(--navy) !important;
}

/* Menu aberto do dropdown (Popover renderizado no body pelo BaseWeb) */
[data-baseweb="popover"],
[data-baseweb="popover"] > div,
[data-baseweb="menu"],
ul[role="listbox"] {
  background-color: var(--input-bg) !important;
  color: #111 !important;
  border-radius: 0 !important;
  border: 1px solid var(--navy) !important;
  box-shadow: 3px 3px 0 var(--shadow) !important;
}
li[role="option"],
[data-baseweb="menu"] li {
  background-color: var(--input-bg) !important;
  color: #111 !important;
  font-family: var(--body) !important;
  font-size: 13px !important;
  padding: 7px 12px !important;
}
li[role="option"]:hover,
li[role="option"][aria-selected="true"],
[data-baseweb="menu"] li:hover {
  background-color: #D9DDFF !important;
  color: var(--navy) !important;
  font-weight: 700 !important;
}

/* ---------- Botões clássicos com relevo ---------- */
.stButton > button, [data-testid="stFormSubmitButton"] button {
  background: #0000A0 !important;
  border-radius: 0 !important;
  border: 2px solid !important;
  border-color: #8E8EFF #000040 #000040 #8E8EFF !important;
  box-shadow: none !important;
  min-height: 38px;
  font-family: var(--body);
  font-weight: 700;
  font-size: 13px;
  padding: 4px 12px !important;
}
.stButton > button *, [data-testid="stFormSubmitButton"] button * { color: #FFF !important; }
.stButton > button:hover, [data-testid="stFormSubmitButton"] button:hover { background: #0000C4 !important; }
.stButton > button:active, [data-testid="stFormSubmitButton"] button:active {
  border-color: #000040 #8E8EFF #8E8EFF #000040 !important;
}
.stButton > button:disabled, [data-testid="stFormSubmitButton"] button:disabled {
  background: #B5B4A8 !important;
  border-color: #D8D7CE #7A7A70 #7A7A70 #D8D7CE !important;
}
.stButton > button:disabled *, [data-testid="stFormSubmitButton"] button:disabled * { color: #ECEAE0 !important; }

/* Botões secundários claros (exemplos rápidos e ações discretas) */
.st-key-atalhos_busca .stButton > button,
.st-key-acoes_secundarias .stButton > button {
  background: var(--panel) !important;
  border-color: #FFFFFF #76766B #76766B #FFFFFF !important;
  min-height: 32px !important;
  font-weight: 400 !important;
  font-size: 12px !important;
}
.st-key-atalhos_busca .stButton > button *,
.st-key-acoes_secundarias .stButton > button * {
  color: var(--navy) !important;
}
.st-key-atalhos_busca .stButton > button:hover,
.st-key-acoes_secundarias .stButton > button:hover {
  background: #E2E5FF !important;
}

/* ---------- Cabeçalho e Rodapé enxutos ---------- */
.bleed { width: 100vw; margin-left: calc(50% - 50vw); }
.rule { border-top: 1px solid #8A8A7E; margin: 0; }

.titlebar {
  background: var(--navy);
  color: #FFF;
  font-family: var(--pixel);
  font-size: 11px;
  height: 32px;
  padding: 0 18px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 2px solid #5C5CC8;
}
.titlebar-left { display: flex; align-items: center; gap: 8px; }
.status-pill {
  font-family: var(--body);
  font-size: 11px;
  font-weight: 700;
  background: var(--panel);
  color: #111;
  padding: 2px 8px;
  border: 1px solid #000;
  display: inline-flex;
  align-items: center;
  gap: 5px;
}
.dot-live { color: var(--ok); font-size: 11px; }
.dot-demo { color: var(--amber); font-size: 11px; }

.site-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  height: 76px;
}
.brand { display: flex; align-items: center; gap: 10px; text-decoration: none !important; }
.brand-name { font-family: var(--pixel); color: var(--blue); font-size: 20px; line-height: 1.1; }
.brand-tag { font-size: 12px; color: #333; margin-top: 3px; }
.site-nav { display: flex; gap: 22px; font-size: 14px; font-weight: 700; }
.bw a, .bw a:visited { color: var(--blue) !important; text-decoration: underline !important; }
.bw a.nav-active { color: #000 !important; text-decoration: none !important; border-bottom: 2px solid var(--navy); padding-bottom: 2px; }

.seal {
  border: 1px solid var(--border);
  background: var(--panel);
  padding: 5px 10px;
  font-size: 11px;
  color: #222;
}
.seal b { color: var(--ok); font-size: 12px; margin-right: 4px; }

/* ---------- Seletor discreto de Modo (Demo / API Real) ---------- */
.st-key-painel_modo {
  max-width: 880px;
  margin: 6px auto 0 !important;
}
.st-key-painel_modo details {
  background: var(--panel) !important;
  border: 1px solid #9A988B !important;
  border-radius: 0 !important;
}
.st-key-painel_modo summary {
  font-family: var(--body) !important;
  font-size: 12px !important;
  color: #333 !important;
  padding: 5px 12px !important;
}
.mode-note { font-size: 12px; color: #333; margin-bottom: 6px; line-height: 1.4; }

.footbar {
  background: var(--navy);
  color: #EAE8DC;
  height: 36px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  margin-top: 12px;
}
.footbar .sep { margin: 0 10px; color: #8E8EFF; }

/* ---------- Tela Home (limpa e equilibrada) ---------- */
.home-grid {
  display: grid;
  grid-template-columns: 220px minmax(0, 1fr) 235px;
  gap: 22px;
  min-height: calc(100vh - var(--chrome) - 24px);
  align-items: center;
  padding: 20px 0;
}
.box {
  border: 1px solid #555;
  background: var(--panel);
  box-shadow: 3px 3px 0 var(--shadow);
}
.box-h {
  background: var(--navy);
  color: #FFF;
  font-weight: 700;
  padding: 6px 10px;
  font-size: 13px;
}
.box ul { list-style: none; margin: 0; padding: 12px 14px; display: flex; flex-direction: column; gap: 11px; }
.box li { display: flex; gap: 8px; align-items: flex-start; font-size: 13px; line-height: 1.35; }
.box li .ico { width: 20px; text-align: center; flex: none; }
.step-num {
  display: inline-block;
  min-width: 18px;
  height: 18px;
  line-height: 18px;
  text-align: center;
  background: var(--navy);
  color: #FFF;
  font-size: 11px;
  font-weight: 700;
  flex: none;
}

.stage {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 20px;
  padding: 16px 12px;
}
.hero-title {
  font-family: var(--pixel);
  color: var(--blue);
  font-size: clamp(34px, 4.5vw, 58px);
  line-height: 1.1;
  text-shadow: 3px 3px 0 #C5C8EE;
  display: flex;
  align-items: center;
  gap: 12px;
}
.hero-sub { font-size: 16px; color: #222; max-width: 500px; line-height: 1.5; }
.bw a.btn, .bw a.btn:visited {
  display: inline-block;
  background: #0000A0;
  color: #FFF !important;
  text-decoration: none !important;
  font-weight: 700;
  font-size: 16px;
  padding: 11px 30px;
  border: 2px solid;
  border-color: #8E8EFF #000040 #000040 #8E8EFF;
}
.bw a.btn:hover { background: #0000C4; }
.home-tip {
  background: var(--note);
  border: 1px solid #B5B070;
  padding: 9px 14px;
  font-size: 12px;
  color: #333;
  max-width: 520px;
}

/* ---------- Tela de Busca / Chat ---------- */
.st-key-janela_assistente {
  border: 1px solid #444;
  background: var(--panel);
  box-shadow: 3px 3px 0 var(--shadow);
  padding: 0 !important;
  gap: 0 !important;
  margin: 14px auto;
  width: 100%;
  max-width: 880px;
}
.win-h {
  background: var(--navy);
  color: #FFF;
  font-weight: 700;
  padding: 0 12px;
  font-size: 13px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.win-meta { font-weight: 400; font-size: 12px; color: #DFE3FF; }

.chat-scroll {
  display: flex;
  flex-direction: column-reverse;
  overflow-y: auto;
  height: calc(100vh - var(--chrome) - 220px);
  min-height: 220px;
  max-height: 460px;
  background: #FFFFFF;
  border-bottom: 1px solid #8A8A7E;
}
.chat-inner { display: flex; flex-direction: column; gap: 10px; padding: 14px 16px; }
.chat-empty {
  margin: auto;
  max-width: 460px;
  text-align: center;
  font-size: 14px;
  line-height: 1.55;
  color: #333;
  padding: 20px 16px;
}
.chat-empty small { display: block; margin-top: 6px; color: #666; font-size: 12px; }

.msg { display: flex; }
.msg.user { justify-content: flex-end; }
.msg.agent { justify-content: flex-start; }
.bubble { max-width: 74%; padding: 8px 12px; font-size: 13.5px; line-height: 1.45; border: 1px solid; }
.msg.user .bubble { background: #E3E6FF; border-color: #7A84D8; }
.msg.agent .bubble { background: var(--note); border-color: #B8B47A; }
.who { display: block; font-weight: 700; font-size: 11px; margin-bottom: 2px; color: var(--navy); }

.dots i {
  display: inline-block; width: 4px; height: 4px; margin-left: 3px; background: var(--navy);
  animation: blink 1.2s steps(1) infinite;
}
.dots i:nth-child(2) { animation-delay: .4s; }
.dots i:nth-child(3) { animation-delay: .8s; }
@keyframes blink { 0% { opacity: 1; } 33% { opacity: .2; } 66% { opacity: 1; } }

.st-key-janela_assistente [data-testid="stForm"] {
  border: 0 !important;
  background: var(--panel);
  padding: 10px 14px 8px !important;
}
.st-key-atalhos_busca {
  padding: 0 14px 10px !important;
  background: var(--panel);
}
.shortcut-label {
  font-size: 11px;
  color: #555;
  padding: 2px 14px 4px;
  background: var(--panel);
}

/* ---------- Tela de Resultados (enxuta, escaneável, estilo Buscapé 2001) ---------- */
.st-key-painel_filtros, .st-key-janela_resultados {
  border: 1px solid #444;
  background: var(--panel);
  box-shadow: 3px 3px 0 var(--shadow);
  padding: 0 !important;
  gap: 0 !important;
  margin: 12px 0;
}
.sidebar-section {
  padding: 10px 12px 4px;
  border-top: 1px solid #C8C6B8;
}
.sidebar-title {
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.4px;
  color: var(--navy);
  padding: 8px 12px 2px;
}
.st-key-painel_filtros [data-testid="stForm"] {
  border: 0 !important;
  padding: 4px 12px 8px !important;
  background: transparent;
}
.st-key-painel_filtros > [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"] [data-testid="stSelectbox"] {
  padding: 4px 12px 6px;
}
.st-key-acoes_secundarias {
  padding: 4px 12px 10px !important;
}
.form-error { color: var(--warn); font-size: 12px; font-weight: 700; padding: 2px 12px 6px; }

.res-banner {
  background: var(--note);
  border-bottom: 1px solid #C8C285;
  padding: 6px 14px;
  font-size: 12px;
  color: #333;
}
.res-empty { padding: 52px 20px; text-align: center; font-size: 14px; line-height: 1.6; color: #555; background: #FFF; }

/* Card de Produto limpo */
.prod-list { background: #FFF; }
.prod {
  display: grid;
  grid-template-columns: 82px minmax(0, 1fr) 175px;
  gap: 14px;
  padding: 14px 16px;
  border-bottom: 1px solid #DCDAD0;
  background: #FFFFFF;
  align-items: start;
}
.prod.top-pick { background: #FDFDF5; border-left: 4px solid #D4A000; padding-left: 12px; }
.prod-thumb-wrap { display: flex; flex-direction: column; align-items: center; gap: 4px; }
.rank-tag {
  font-size: 11px;
  font-weight: 700;
  color: #FFF;
  background: var(--navy);
  width: 100%;
  text-align: center;
  padding: 2px 0;
}
.rank-tag.gold { background: #9E7400; color: #FFF; }
.prod-img {
  width: 80px;
  height: 80px;
  border: 1px solid #B8B6A8;
  background: #FAF9F4;
  font-size: 28px;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}
.prod-img img { width: 100%; height: 100%; object-fit: contain; background: #FFF; }

.prod-title {
  font-weight: 700;
  font-size: 14.5px;
  color: var(--navy);
  line-height: 1.32;
}
.prod-title a, .prod-title a:visited { color: var(--navy) !important; text-decoration: none !important; }
.prod-title a:hover { text-decoration: underline !important; color: var(--blue) !important; }

.prod-meta {
  font-size: 12px;
  color: #444;
  margin-top: 4px;
  line-height: 1.4;
}
.meta-sep { margin: 0 6px; color: #999; }
.badge-inline {
  display: inline-block;
  font-size: 11px;
  padding: 0 5px;
  border: 1px solid #9BC49B;
  background: #EAF7EA;
  color: var(--ok);
  font-weight: 700;
}
.badge-inline.partial {
  border-color: #D8B972;
  background: #FFF6DF;
  color: var(--amber);
}

.prod-highlights {
  margin-top: 6px;
  font-size: 12px;
  color: #222;
  line-height: 1.42;
}
.hl-item { margin: 2px 0; }
.hl-ok { color: var(--ok); font-weight: 700; margin-right: 4px; }
.hl-warn { color: var(--amber); font-weight: 700; margin-right: 4px; }

/* Gavetas expansíveis discretas (<details>) — zero poluição visual por padrão */
details.retro-details {
  margin-top: 6px;
  font-size: 11.5px;
  color: #333;
}
details.retro-details > summary {
  cursor: pointer;
  color: var(--blue);
  font-weight: 700;
  user-select: none;
  list-style: none;
  display: inline-block;
}
details.retro-details > summary::-webkit-details-marker { display: none; }
details.retro-details > summary:hover { text-decoration: underline; }
.details-box {
  margin-top: 5px;
  padding: 7px 10px;
  background: var(--panel);
  border: 1px solid #C8C6B8;
  line-height: 1.45;
}
.crit-mini-row {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  padding: 2px 0;
  border-bottom: 1px dotted #D5D3C5;
}
.crit-mini-row:last-child { border-bottom: 0; }
.offer-cmp-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  padding: 3px 0;
  border-bottom: 1px dotted #D5D3C5;
}
.offer-cmp-row:last-child { border-bottom: 0; }

/* Coluna de Preço e Nota */
.prod-price {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 3px;
  text-align: right;
}
.price { font-size: 19px; font-weight: 700; color: var(--blue); white-space: nowrap; }
.price-sub { font-size: 11px; color: #555; }
.score-wrap {
  margin-top: 4px;
  width: 118px;
  text-align: right;
}
.score-label { font-size: 11px; color: #333; font-weight: 700; }
.score-bar {
  width: 100%;
  height: 7px;
  background: #DDDCD0;
  border: 1px solid #888;
  margin-top: 2px;
}
.score-fill { height: 100%; background: var(--ok); }

.offer-btn {
  display: inline-block;
  margin-top: 6px;
  padding: 5px 12px;
  font-size: 12px;
  font-weight: 700;
  background: #0000A0;
  color: #FFF !important;
  border: 2px solid;
  border-color: #8E8EFF #000040 #000040 #8E8EFF;
  text-decoration: none !important;
}
.offer-btn:hover { background: #0000C4; }

/* Paginação */
.st-key-paginacao {
  min-height: 48px;
  border-top: 1px solid #8A8A7E;
  background: var(--panel);
  padding: 6px 12px !important;
}
.st-key-paginacao [data-testid="stHorizontalBlock"] { gap: 6px; align-items: center; }
.st-key-paginacao .stButton > button { min-height: 30px; padding: 0 6px !important; font-size: 12px; }
.st-key-pg_atual button:disabled {
  background: #FFF !important;
  border-color: #76766B #FFF #FFF #76766B !important;
}
.st-key-pg_atual button:disabled * { color: var(--navy) !important; font-weight: 700 !important; }
.page-info { font-size: 12px; color: #333; }

/* Resumo lateral compacto */
.crit { border-top: 1px solid #999; margin-top: 4px; }
.crit-h { font-weight: 700; font-size: 12px; background: #DDDAD0; padding: 6px 12px; color: #111; border-bottom: 1px solid #B5B3A6; }
.crit-body { padding: 8px 12px 12px; }
.crit-row { font-size: 12px; margin: 0 0 6px; color: #222; }
.crit-row b { color: var(--navy); margin-right: 4px; }
.crit-foot { font-size: 11px; color: #555; margin-top: 8px; padding-top: 6px; border-top: 1px dotted #BBB; line-height: 1.35; }

.page-fill {
  display: flex; align-items: center; justify-content: center;
  min-height: calc(100vh - var(--chrome) - 60px);
}

@media (max-width: 900px) {
  .home-grid { grid-template-columns: 1fr; }
  .prod { grid-template-columns: 1fr; }
  .prod-price { align-items: flex-start; text-align: left; }
  .score-wrap { text-align: left; }
  .site-head { height: auto; padding: 10px 0; flex-wrap: wrap; }
}
"""
