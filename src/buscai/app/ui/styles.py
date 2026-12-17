"""CSS global do BuscaAI — estética Web 1.0 anos 2000 fiel à identidade visual escolhida."""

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
  --retro-mono: 'Courier New', Courier, monospace;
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
  max-width: 1260px !important;
  padding: 0 22px 0 !important;
}
[data-testid="stVerticalBlock"] { gap: 0.45rem; }

[data-testid="stElementContainer"], div.element-container,
[data-testid="stMarkdown"], [data-testid="stMarkdownContainer"],
[data-testid="stBidiComponent"] {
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
.st-key-atalhos_busca .stButton > button:hover:not(:disabled),
.st-key-acoes_secundarias .stButton > button:hover:not(:disabled) {
  background: #E2E5FF !important;
}
.st-key-atalhos_busca .stButton > button:disabled,
.st-key-acoes_secundarias .stButton > button:disabled {
  background: #D8D7CE !important;
  border-color: #D8D7CE #7A7A70 #7A7A70 #D8D7CE !important;
  cursor: not-allowed !important;
  opacity: 0.72 !important;
}
.st-key-atalhos_busca .stButton > button:disabled *,
.st-key-acoes_secundarias .stButton > button:disabled * {
  color: #76766B !important;
}

/* ---------- Cabeçalho e Rodapé fiéis à identidade visual ---------- */
.bleed { width: 100vw; margin-left: calc(50% - 50vw); }
.rule { border-top: 1px solid #6E6E62; margin: 0; }

.titlebar {
  background: var(--navy);
  color: #FFF;
  font-family: var(--retro-mono);
  font-weight: 700;
  font-size: 14px;
  letter-spacing: 0.2px;
  height: 32px;
  padding: 0 18px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 2px solid #5C5CC8;
}
.titlebar-left { display: flex; align-items: center; gap: 9px; }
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
  min-height: 78px;
  padding: 6px 0;
}
.brand { display: flex; align-items: center; gap: 11px; text-decoration: none !important; }
.brand-name { font-family: var(--pixel); color: var(--blue); font-size: 20px; line-height: 1.1; }
.brand-tag { font-size: 12.5px; color: #222; margin-top: 4px; font-weight: 700; }
.site-nav { display: flex; gap: 22px; font-size: 14px; font-weight: 700; flex-wrap: wrap; }
.bw a, .bw a:visited { color: var(--blue) !important; text-decoration: underline !important; }
.bw a.nav-active { color: #000 !important; text-decoration: none !important; border-bottom: 2px solid var(--navy); padding-bottom: 2px; }

.seal {
  display: flex;
  align-items: center;
  gap: 9px;
  border: 1px solid #666;
  background: var(--panel);
  padding: 6px 12px;
  box-shadow: 2px 2px 0 var(--shadow);
}
.seal-title {
  color: var(--ok);
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.3px;
  line-height: 1.15;
}
.seal-sub {
  font-size: 11px;
  color: #222;
  margin-top: 2px;
  line-height: 1.15;
}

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
  border-radius: 0 !important;
}
.st-key-painel_modo details[open] > summary {
  background-color: var(--navy) !important;
  color: #FFF !important;
  border-radius: 0 !important;
}
.st-key-painel_modo details[open] > summary:hover {
  background-color: #0000C4 !important;
  color: #FFF !important;
}
.st-key-painel_modo details[open] > summary p,
.st-key-painel_modo details[open] > summary span,
.st-key-painel_modo details[open] > summary svg {
  color: #FFF !important;
  fill: currentColor !important;
}
.mode-note { font-size: 12px; color: #333; margin-bottom: 6px; line-height: 1.4; }

.footbar {
  background: var(--navy);
  color: #F2F0E6;
  min-height: 38px;
  padding: 6px 18px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-wrap: wrap;
  text-align: center;
  font-size: 12px;
  margin-top: 12px;
}
.footbar .sep { margin: 0 10px; color: #8E8EFF; }

/* ---------- Tela Home (Identidade Visual Original + Busca Direta) ---------- */
.st-key-home_portal {
  padding: 18px 0 12px !important;
  min-height: calc(100vh - var(--chrome) - 36px);
  display: flex;
  flex-direction: column;
  justify-content: center;
}
.home-grid {
  display: grid;
  grid-template-columns: 220px minmax(0, 1fr) 240px;
  gap: 22px;
  align-items: center;
  padding: 20px 0;
}
.box {
  border: 1px solid #4A4A42;
  background: var(--panel);
  box-shadow: 3px 3px 0 var(--shadow);
}
.box-h {
  background: var(--navy);
  color: #FFF;
  font-weight: 700;
  padding: 6px 10px;
  font-size: 13px;
  text-align: center;
}
.box ul { list-style: none; margin: 0; padding: 12px 14px; display: flex; flex-direction: column; gap: 10px; }
.box li { display: flex; gap: 8px; align-items: center; font-size: 13px; line-height: 1.35; }
.box li .ico { width: 20px; text-align: center; flex: none; font-size: 15px; }
.box li.cat-more {
  margin-top: 4px;
  padding-top: 8px;
  border-top: 1px dotted #A8A698;
  justify-content: center;
  font-weight: 700;
  font-size: 12.5px;
}
.why-list li { align-items: flex-start; gap: 8px; }
.why-check {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 17px;
  height: 17px;
  background: #E5F6E5;
  border: 1px solid var(--ok);
  color: var(--ok);
  font-size: 11px;
  font-weight: 700;
  flex: none;
  margin-top: 1px;
}

.stage-top {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 14px;
  padding: 8px 8px 6px;
}
.hero-title {
  font-family: var(--pixel);
  color: var(--blue);
  font-size: clamp(34px, 4.4vw, 56px);
  line-height: 1.1;
  text-shadow: 3px 3px 0 #C5C8EE;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
}
.hero-headings {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.hero-h1 {
  font-family: var(--retro-mono);
  font-size: clamp(19px, 2.2vw, 25px);
  font-weight: 700;
  color: #111;
  letter-spacing: -0.3px;
}
.hero-h2 {
  font-family: var(--retro-mono);
  font-size: clamp(16px, 1.9vw, 21px);
  font-weight: 700;
  color: #1A1A1A;
  letter-spacing: -0.3px;
}
.hero-pillars {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 18px;
  font-size: 14px;
  font-weight: 700;
  margin-top: 2px;
}

.st-key-palco_home [data-testid="stForm"] {
  background: var(--panel);
  border: 1px solid #6E6E62 !important;
  box-shadow: 2px 2px 0 var(--shadow);
  padding: 10px 12px !important;
  margin: 8px auto 10px !important;
  max-width: 560px;
}

.stage-bottom {
  display: flex;
  justify-content: center;
  padding: 2px 4px 6px;
}
.novo-strip {
  background: var(--note);
  border: 1px solid #9A955E;
  padding: 8px 14px;
  font-size: 13px;
  font-weight: 700;
  color: #111;
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  justify-content: center;
  gap: 10px;
  max-width: 560px;
}
.novo-badge {
  background: #D42020;
  color: #FFF;
  font-size: 11px;
  font-weight: 700;
  padding: 2px 7px;
  border: 1px solid #780000;
  letter-spacing: 0.4px;
  transform: rotate(-3deg);
  display: inline-block;
}

/* ---------- Tela: Como Funciona (Visual em 4 cards ilustrados) ---------- */
.how-wrap {
  max-width: 980px;
  margin: 18px auto 14px;
}
.how-body {
  padding: 18px 18px 18px;
}
.how-cards-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}
.how-card {
  background: #FFFFFF;
  border: 1px solid #9A988B;
  box-shadow: 2px 2px 0 #D2D0C2;
  padding: 12px 10px 14px;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 6px;
}
.how-badge {
  background: var(--navy);
  color: #FFF;
  font-size: 10.5px;
  font-weight: 700;
  padding: 2px 8px;
  letter-spacing: 0.4px;
}
.how-art {
  height: 80px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin: 2px 0;
}
.how-step-title {
  font-weight: 700;
  font-size: 14px;
  color: var(--navy);
}
.how-step-desc {
  font-size: 12.5px;
  color: #333;
  line-height: 1.38;
}
.sxs-how-table {
  width: 100%;
  border-collapse: collapse;
  margin-top: 16px;
  font-size: 13px;
  background: #FFF;
  border: 1px solid #9A988B;
}
.sxs-how-table th, .sxs-how-table td {
  padding: 8px 12px;
  border: 1px solid #CFCDBE;
  text-align: left;
}
.sxs-old-head {
  background: #F6E2E2;
  color: var(--warn);
  font-weight: 700;
  width: 40%;
}
.sxs-new-head {
  background: #DFF2DF;
  color: var(--ok);
  font-weight: 700;
  width: 42%;
}
.sxs-old-cell {
  background: #FCF6F6;
  color: #553333;
}
.sxs-new-cell {
  background: #F4FBF4;
  color: #143614;
}
.how-credits {
  margin-top: 16px;
  background: var(--note);
  border: 1px solid #B5B070;
  padding: 12px 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
}
.how-credits-title {
  font-weight: 700;
  font-size: 13.5px;
  color: var(--navy);
}
.how-credits-sub {
  font-size: 12.5px;
  color: #333;
  margin-top: 3px;
}
.bw a.btn-sm, .bw a.btn-sm:visited {
  display: inline-block;
  background: #0000A0;
  color: #FFF !important;
  text-decoration: none !important;
  font-weight: 700;
  font-size: 13px;
  padding: 7px 16px;
  border: 2px solid;
  border-color: #8E8EFF #000040 #000040 #8E8EFF;
}
.bw a.btn-sm:hover { background: #0000C4; }

/* ---------- Tela de Busca / Chat (Central e Lateral Contínuo) ---------- */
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
.st-key-janela_assistente_lateral {
  border: 1px solid #444;
  background: var(--panel);
  box-shadow: 3px 3px 0 var(--shadow);
  padding: 0 !important;
  gap: 0 !important;
  margin: 12px 0;
  width: 100%;
}
.st-key-janela_assistente_lateral .chat-scroll {
  height: 360px;
  min-height: 260px;
  max-height: 420px;
}
.st-key-janela_assistente_lateral .bubble {
  max-width: 88%;
  font-size: 13px;
}
.st-key-janela_assistente_lateral [data-testid="stForm"] {
  border: 0 !important;
  background: var(--panel);
  padding: 10px 12px 6px !important;
}
.win-h {
  background: var(--navy);
  color: #FFF;
  font-weight: 700;
  padding: 0 12px;
  font-size: 13px;
  min-height: 32px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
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

/* ---------- Tela de Resultados e Barra Rápida de Ordenação/Preço ---------- */
.st-key-barra_resultados_topo {
  border: 1px solid #444;
  background: var(--panel);
  box-shadow: 3px 3px 0 var(--shadow);
  padding: 0 0 8px !important;
  gap: 0 !important;
  margin: 12px 0 10px;
}
.st-key-barra_resultados_topo [data-testid="stHorizontalBlock"] {
  padding: 6px 12px 2px;
}
.st-key-barra_resultados_topo [data-testid="stForm"] {
  border: 0 !important;
  padding: 0 !important;
  background: transparent;
}
.st-key-barra_resultados_topo [data-testid="stForm"] [data-testid="stHorizontalBlock"] {
  padding: 0 !important;
}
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

.decision-guide {
  background: #EEF6EA;
  border-bottom: 1px solid #AFC8A5;
  padding: 8px 14px;
  font-size: 12.5px;
  line-height: 1.45;
  color: #1A2E1A;
}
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
.hl-trade { color: #3D528C; font-weight: 700; margin-right: 4px; }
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

/* Painel Tira-Dúvidas RAG e Comparador Lado a Lado */
.st-key-painel_consultor {
  border: 1px solid #444;
  background: var(--panel);
  box-shadow: 3px 3px 0 var(--shadow);
  padding: 0 0 12px !important;
  margin: 12px 0 4px;
}
.st-key-painel_consultor [data-testid="stForm"] {
  border: 0 !important;
  padding: 8px 14px 4px !important;
  background: transparent;
}
.advisor-note {
  font-size: 12px;
  color: #333;
  padding: 8px 14px 0;
  line-height: 1.4;
}
.rag-answer {
  margin: 8px 14px 2px;
  padding: 10px 12px;
  background: #FFFFFF;
  border: 1px solid #9A988B;
  font-size: 13px;
  line-height: 1.5;
}
.rag-answer-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 4px;
  color: var(--navy);
}
.rag-q { font-size: 12px; color: #555; margin-bottom: 4px; }
.rag-a { color: #111; }

/* Matriz Side-by-Side (SxS) de Comparação de Produtos */
.sxs-wrap {
  margin: 10px 14px 4px;
  border: 1px solid #6E6E62;
  background: #FFFFFF;
  box-shadow: 2px 2px 0 #C8C6B8;
}
.sxs-title-bar {
  background: #DFE3FF;
  border-bottom: 1px solid #8E96D8;
  padding: 7px 12px;
  font-size: 13px;
  color: var(--navy);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}
.sxs-legend { font-size: 11.5px; color: #333; font-weight: 400; }
.sxs-win-dot { color: var(--ok); font-weight: 700; }
.sxs-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12.5px;
  table-layout: fixed;
}
.sxs-table th, .sxs-table td {
  border: 1px solid #D5D3C5;
  padding: 8px 10px;
  vertical-align: middle;
  text-align: left;
  word-wrap: break-word;
}
.sxs-crit-col {
  width: 20%;
  background: #ECEAE0;
  color: var(--navy);
  font-weight: 700;
}
.sxs-prod-col {
  width: 40%;
  background: var(--panel);
  vertical-align: top !important;
}
.sxs-prod-head {
  font-weight: 700;
  font-size: 13px;
  color: var(--navy);
  line-height: 1.3;
}
.sxs-prod-head a, .sxs-prod-head a:visited { color: var(--navy) !important; text-decoration: none !important; }
.sxs-prod-head a:hover { text-decoration: underline !important; color: var(--blue) !important; }
.sxs-badges {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  margin-top: 5px;
}
.sxs-pill {
  display: inline-block;
  font-size: 10.5px;
  font-weight: 700;
  padding: 1px 6px;
  border: 1px solid;
}
.sxs-pill.win { background: #FFF7D6; border-color: #C99A00; color: #6E5200; }
.sxs-pill.save { background: #E6F6E6; border-color: #7DB87D; color: var(--ok); }
.sxs-crit-cell {
  font-weight: 700;
  color: #222;
  background: #F8F7F1;
}
.sxs-price-cell { font-size: 15px; color: var(--blue); }
.sxs-win {
  background: #ECF8EC !important;
}
.sxs-delta {
  font-size: 11px;
  font-weight: 700;
  color: var(--ok);
}
.sxs-score-line { margin-bottom: 3px; }
.sxs-diff-row td { background: #FFFEF5; }
.sxs-diff-row td.sxs-crit-cell { background: #F5F2DC; }
.sxs-diff-tag {
  display: inline-block;
  font-size: 11px;
  font-weight: 700;
  color: #9A5B00;
  background: #FFF0CC;
  border: 1px solid #D8B46A;
  padding: 0 4px;
  margin-left: 3px;
}
.sxs-verdict {
  background: var(--note);
  border-top: 1px solid #C8C285;
  padding: 8px 12px;
  font-size: 12.5px;
  color: #111;
}
.cmp-warn-box {
  margin: 8px 14px 4px;
  padding: 10px 14px;
  background: #FFF6D6;
  border: 1px solid #C99A00;
  color: #5C4300;
  font-size: 13px;
  line-height: 1.45;
}
.cmp-warn-banner {
  background: #FFF6D6;
  border-bottom: 1px solid #D8B46A;
  padding: 7px 12px;
  font-size: 12px;
  color: #5C4300;
}

/* Resumo lateral compacto */
.crit { border-top: 1px solid #999; margin-top: 4px; }
.crit-h { font-weight: 700; font-size: 12px; background: #DDDAD0; padding: 6px 12px; color: #111; border-bottom: 1px solid #B5B3A6; }
.crit-body { padding: 8px 12px 12px; }
.crit-row { font-size: 12px; margin: 0 0 6px; color: #222; }
.crit-row b { color: var(--navy); margin-right: 4px; }
.crit-foot { font-size: 11px; color: #555; margin-top: 8px; padding-top: 6px; border-top: 1px dotted #BBB; line-height: 1.35; }

/* Progresso em Tempo Real (Busca Ao Vivo Web 1.0) */
.lp-bubble { max-width: 96% !important; width: 100%; }
.live-prog { margin-top: 3px; }
.lp-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  font-size: 11px;
  color: var(--navy);
  margin-bottom: 4px;
}
.lp-head span {
  font-family: "Courier New", monospace;
  font-weight: 700;
  color: #444;
}
.lp-bar {
  display: grid;
  grid-template-columns: repeat(10, 1fr);
  gap: 2px;
  padding: 2px;
  background: #DFDDD2;
  border: 1px solid;
  border-color: #777 #FFF #FFF #777;
  margin-bottom: 7px;
}
.lp-seg {
  display: block;
  height: 9px;
  background: #ECEAE0;
}
.lp-seg.on {
  background: #000099;
}
.lp-list {
  display: flex;
  flex-direction: column;
  gap: 3px;
  font-size: 12px;
  line-height: 1.35;
}
.lp-row {
  display: flex;
  align-items: flex-start;
  gap: 6px;
}
.lp-ico {
  font-family: "Courier New", monospace;
  font-weight: 700;
  min-width: 12px;
  text-align: center;
}
.lp-row.done { color: #1E5E2F; }
.lp-row.curr { color: var(--navy); font-weight: 700; }
.lp-row.todo { color: #78776E; }
.rag-live-slot {
  margin: 6px 14px 4px;
  padding: 8px 10px;
  background: #FDFCF5;
  border: 1px solid #9A988B;
}

.page-fill {
  display: flex; align-items: center; justify-content: center;
  min-height: calc(100vh - var(--chrome) - 60px);
}

@media (max-width: 900px) {
  .home-grid { grid-template-columns: 1fr; }
  .how-cards-grid { grid-template-columns: 1fr 1fr; }
  .how-vs { grid-template-columns: 1fr; }
  .prod { grid-template-columns: 1fr; }
  .prod-price { align-items: flex-start; text-align: left; }
  .score-wrap { text-align: left; }
  .site-head { height: auto; padding: 10px 0; flex-wrap: wrap; }
}
"""
