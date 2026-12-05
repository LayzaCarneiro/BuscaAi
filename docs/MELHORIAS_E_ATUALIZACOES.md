# Registro de Melhorias e Atualizações — BuscaAI (`v0.2.0`)

> **Data:** 29/11/2026  
> **Escopo:** Recuperação do ambiente local, pré-carregamento do modelo semântico E5, correções multiplataforma, integração completa da interface Streamlit ao motor `v0.2.0` e ampliação da suíte de testes automatizados.

---

## 1. Ambiente Local e Modelo Semântico

1. **Recriação limpa do `.venv` e limpeza de artefatos órfãos:**
   - Recriado o ambiente virtual Python em `.venv` com caminhos atualizados para o diretório atual do repositório (corrigindo *shebangs* quebrados após mudança de pasta) e removido o diretório residual `path/to/venv`.
   - Instalados os pacotes editáveis completos `pip install -e ".[dev,semantic,ui]"` (`fastapi`, `uvicorn`, `sentence-transformers`, `torch`, `streamlit`, `pytest`, `pytest-cov`, `ruff`, `mypy`), validados via `pip check` sem conflitos.
2. **Pré-carregamento e validação do modelo `intfloat/multilingual-e5-small`:**
   - Executado `scripts/preload_embedding_model.py`, baixando e verificando localmente os pesos `safetensors` (`384` dimensões) em CPU.
3. **Criação do template `.env.example`:**
   - Adicionado [`.env.example`](../.env.example) na raiz (referenciado no `README.md` e `.gitignore`, mas antes ausente), contendo *placeholders* seguros para Gemini, eBay, chaves B2B da API, câmbio, embeddings e variáveis da interface Streamlit.

---

## 2. Correções de Compatibilidade e Qualidade no Core/Testes

1. **Compatibilidade com `sentence-transformers >= 5.x` (`src/buscai/semantic/embeddings.py`):**
   - Atualizado `SentenceTransformerEmbeddingProvider.ensure_loaded()` para priorizar `get_embedding_dimension()` antes do fallback legado `get_sentence_embedding_dimension()`, eliminando `FutureWarning` em versões recentes da biblioteca.
2. **Suporte multiplataforma (macOS/Linux/Windows) nos benchmarks E5 (`tests/integration/test_e5_concurrency_and_stability.py`):**
   - Corrigida a medição de memória RSS em `_get_rss_mb()` e no subprocesso de *cold start* (`test_phase4_performance_benchmarks_and_cold_start`), que antes invocava `ctypes.windll.kernel32` incondicionalmente (restrito ao Windows) e falhava em macOS/Linux. Agora utiliza `resource.getrusage` em sistemas POSIX mantendo `ctypes.windll` no Windows.
3. **Blindagem contra anúncios "Not Tested" / "For Parts" disfarçados de usados (`src/buscai/semantic/representation.py` e `src/buscai/validation/validator.py`):**
   - Detectado em tráfego real da eBay que vendedores cadastram itens com defeito ou não testados sob `Condition: Used` informando `"Not Tested"`, `"Untested"` ou `"Defective"` apenas no título. `_extract_condition_bucket()` agora inspeciona marcadores de peças/não testado em ambos (`condition` e `title`) com precedência sobre `Used`, e `EvidenceValidator` passa a aplicar `hard:functional_condition` em todas as categorias quando o usuário não pede peças explicitamente — evitando que itens sem garantia funcional assumam o topo do ranking de custo-benefício.
4. **Remoção de título duplicado na mensagem de chat (`src/buscai/api/chat.py`):**
   - Removida a repetição redundante de `canonical_title` em `_build_success_message()` quando `explanation.summary` já inicia pelo título canônico do grupo.

---

## 3. Integração e Modernização da Interface Streamlit (`src/buscai/app/`)

A interface em `src/buscai/app/` foi desconectada do fluxo legado (`DummyJsonCatalog` + mocks parciais que não renderizavam produtos) e integrada integralmente aos contratos `ChatRequest` / `ChatResponse` / `SearchResponseSchema` do **BuscaAI `v0.2.0`**, preservando sua identidade visual clássica Web 1.0:

- **[`src/buscai/app/service/agent_gateway.py`](../src/buscai/app/service/agent_gateway.py):**
  - Implementado roteamento explícito e seguro por `BUSCAAI_UI_MODE` (`auto`, `api`, `direct`, `demo`), mantendo retrocompatibilidade com `BUSCAAI_USE_MOCK`.
  - **Modo `api`:** consome `POST /v1/chat` via `httpx` com cabeçalhos `X-API-Key` e `X-Request-ID`.
  - **Modo `direct`:** executa `SearchOrchestrator` em memória (`Gemini` + `eBay Browse API` + `E5` + `ValidationPipeline` + `RankingPipeline`) reutilizando clientes de infraestrutura de forma *thread-safe* sem cachear anúncios.
  - **Modo `demo`:** executa o mesmo grafo `SearchOrchestrator` sobre provedores sintéticos offline.
  - **Conformidade eBay e Segurança:** removidos todos os `print()` de depuração que despejavam objetos no `stdout`; aplicada sanitização de histórico conversacional (`sanitize_conversation_history`) armazenando apenas `assistant_turn_summary` entre turnos.
- **[`src/buscai/app/service/demo_provider.py`](../src/buscai/app/service/demo_provider.py):**
  - Criados `DemoIntentExtractor` e `DemoSearchBackend` cobrindo as 4 categorias MVP (`notebook`, `smartphone`, `monitor`, `fone de ouvido`), extração de orçamento em BRL, marcas, exclusões, especificações técnicas, esclarecimentos para consultas vagas e ofertas duplicadas para demonstrar deduplicação e rejeição de *hard constraints* offline.
- **[`src/buscai/app/ui/components.py`](../src/buscai/app/ui/components.py) & [`src/buscai/app/ui/styles.py`](../src/buscai/app/ui/styles.py):**
  - **Tema claro integral nos dropdowns (`selectbox`):** adicionado [`.streamlit/config.toml`](../.streamlit/config.toml) na raiz do repositório (`base = "light"`) e regras explícitas para `[data-baseweb="select"]`, `[data-baseweb="popover"]`, `ul[role="listbox"]` e `li[role="option"]`, garantindo fundo claro (`#FDFCF7`) e contraste legível tanto no campo fechado quanto na lista aberta.
  - **Hierarquia visual limpa estilo anos 2000 (sem poluição de informações):** enxugados o cabeçalho, o rodapé (barra compacta substituindo caixas pesadas) e os cards de produtos — mantendo em destaque apenas foto real, posição (`🏆 #1` destacado), linha única de metadados (`✔ Verificado · Condição · Marca · Frete · Vendedor`), até 2 pontos fortes objetivos, preço estimado em `R$` e barra visual de nota (`Nota X/100`).
  - **Gavetas expansíveis sob demanda (`<details>`):** adicionados os blocos recolhidos por padrão `▸ Detalhes da avaliação` (mostrando pesos e notas individuais de cada critério) e `▸ Comparar as N ofertas deste produto` (quando há ofertas deduplicadas), entregando transparência total sem sobrecarregar a leitura inicial.
- **[`src/buscai/app/app.py`](../src/buscai/app/app.py):**
  - **Formulário de busca enxuto + Sugestões rápidas de 1 clique:** linha única com `Perfil de prioridade` + `Mensagem` + `Enviar`, acompanhada de 4 botões de exemplo imediato quando o chat está vazio.
  - **Ordenação instantânea na tela de resultados:** seletor `Ordenar resultados` (`Recomendação BuscaAI`, `Menor preço estimado`, `Melhor reputação do vendedor`) operando em memória sem consumir cota externa.
  - **Refino rápido direto na barra lateral (`Ajustar pedido com IA`):** permite complementar critérios (ex.: `"só condição novo"`, `"marca Dell"`) diretamente na tela de resultados mantendo o histórico multi-turn sanitizado.

---

## 4. Novos Testes Automatizados e Validação Final

- Criado [`tests/test_streamlit_ui_and_gateway.py`](../tests/test_streamlit_ui_and_gateway.py) cobrindo:
  - Resolução de modos (`auto`, `demo`, `api`, `direct` e legado `BUSCAAI_USE_MOCK`).
  - Fluxo conversacional multi-turn (esclarecimento -> busca ranqueada -> rejeição estrita de *hard constraints* -> ausência de vazamento em `stdout` e no resumo conversacional).
  - Cliente HTTP `/v1/chat` autenticado via `MockTransport`.
  - Sanitização anti-XSS e bloqueio de URLs `javascript:` nos componentes HTML.
  - Simulação ponta a ponta *headless* da aplicação Streamlit com `streamlit.testing.v1.AppTest`.
---

## 5. Expansão para Busca Aberta Universal (`feat/open-category-search`)

Liberada a busca inteligente para **qualquer categoria de produto** na eBay Browse API (`EBAY_US`), preservando 100% da validação especialista profunda nas 4 categorias do registro (`notebook`, `smartphone`, `monitor` e `fone de ouvido`):

1. **Extração bilíngue enxuta (`src/userintent/schema.py` & `src/userintent/prompt.py`):**
   - Adicionado o campo opcional `search_query_en` em `UserIntent`, instruindo o Gemini a fornecer os termos objetivos de busca do produto já em inglês comercial (`EN-US`) sem valores monetários nem adjetivos subjetivos.
2. **Planejamento determinístico híbrido (`src/buscai/search/query_builder.py`):**
   - Adicionados `OPEN_CATEGORY_EN_MAP`, `translate_open_category_en()` e `sanitize_open_search_query_en()` (que higieniza `search_query_en` removendo eventuais cláusulas de preço/moeda e palavras subjetivas), além de extratores universais de medidas (`pessoas/lugares`, `litros`, `volts`, `bar`, `inox`, `impermeável`, `mecânico`, `ergonômico`).
3. **Validação universal com bloqueio de acessórios avulsos (`src/buscai/validation/validator.py`):**
   - Criado `_evaluate_open_category_criterion()`: confirma evidência da categoria aberta em `categories` ou `title` da eBay e **rejeita automaticamente capas, películas, cabos, caixas vazias e peças de reposição** quando o usuário pediu o produto principal (liberando acessórios apenas quando pedidos explicitamente, ex.: *"capa para tablet"*).
   - Atributos livres em PT-BR sem tradução literal cadastrada em categorias abertas são tratados como `soft` para avaliação semântica multilíngue pelo `intfloat/multilingual-e5-small`, evitando falsos negativos por idioma enquanto mantém orçamento, marca, condição funcional e especificações mapeadas como restrições rígidas (`hard`).
4. **Testes dedicados (`tests/test_open_category_search.py`):**
   - Cobertura unitária e de integração (435 testes offline passando + validação real na API da eBay em categorias abertas como *cafeteira expresso*, *teclado mecânico* e *barraca de camping*).

---

## 6. Preparação para URL Pública em Modo Demo + Flag/Senha para API Real (`feat/cloud-demo-deploy`)

1. **Suporte nativo ao Streamlit Community Cloud (`src/buscai/app/requirements.txt` & `secrets.toml.example`):**
   - Criado `src/buscai/app/requirements.txt` enxuto utilizando `fastembed` (ONNX Runtime ~150 MB RAM) em vez de PyTorch pesado, respeitando com folga o limite de 1 GB de RAM gratuita do Streamlit Cloud sem interferir no `requirements.txt`/`Dockerfile` do backend B2B.
   - `agent_gateway.py` agora lê automaticamente `st.secrets` além de `.env`/`os.environ` e seleciona `FastEmbedEmbeddingProvider` quando `sentence-transformers` não está instalado.
2. **Flag global (`BUSCAAI_UI_MODE`) + Senha de apresentador (`BUSCAAI_ADMIN_PASSCODE`):**
   - Mantendo `BUSCAAI_UI_MODE="demo"`, todos os visitantes da URL pública utilizam o catálogo demonstrativo (zero chamadas ao Gemini/eBay).
   - Adicionada gaveta discreta no rodapé (`⚙ Motor atual`) que permite ao apresentador destravar a **API Real apenas na própria sessão** via `BUSCAAI_ADMIN_PASSCODE` (comparação em tempo constante com `secrets.compare_digest`), ou alternar livremente entre Demo e Ao Vivo em ambiente local.
   - Documentado o passo a passo completo em [`DEPLOY_DEMO_URL.md`](DEPLOY_DEMO_URL.md).

---

## 9. Alinhamento à Proposta Original e Identidade Visual Anos 2000 (`feat/brand-identity-alignment`)

- **Identidade de marca, slogan e créditos oficiais:**
  - Barra superior retrô com ícone pixelado de carrinho + **`BuscaAI - Guia de Compras Inteligente`**.
  - Cabeçalho do portal com logo **`BUSCAAI`** + slogan oficial **`Busca inteligente. Escolhas melhores.`**, navegação funcional (`Home`, `Como Funciona`, `Buscar`, `Recomendações`) e selo retrô com cadeado pixel art (`COMPRA CONSCIENTE / Ofertas validadas por evidência`).
  - Rodapé institucional unificado com **`BuscaAI — Busca inteligente. Escolhas melhores.`**, **`Trabalho de Extensão 3`** e **`© Layza, Erley, Gustavo, Jonas e Waldeney - All rights reserved`**.
- **Home fiel ao mockup da equipe + busca imediata:**
  - Coluna esquerda **`Categorias`** com as 7 categorias da identidade visual (`Informática`, `Eletrônicos`, `Livros`, `Casa & Decoração`, `Esportes`, `Moda` e `Games`) + atalho `» Ver todas (busca livre)`, todas operacionais tanto em Modo Demo quanto na API Real.
  - Palco central com logo **`BuscaAI`**, subtítulos **`Guia de Compras Inteligente`** e **`Sistema Semântico de Recomendação`**, os 4 pilares (`🔍 Busque`, `📖 Compare`, `⭐ Recomende`, `📊 Economize`), **barra de busca direta na própria Home** e faixa retrô **`NOVO!`** sem poluição visual.
  - Coluna direita **`Por que usar o BuscaAI?`** com destaques objetivos em estilo Web 1.0.
- **Nova página `Como Funciona` (`?page=como_funciona`):** explica de forma clara e visual as 5 etapas do Sistema Semântico de Recomendação e apresenta a ficha acadêmica do Trabalho de Extensão 3.
- **Expansão do Modo Demo e normalização de acentos:** adicionados itens demonstrativos realistas para `Livros`, `Esportes`, `Moda` e `Games` em `demo_provider.py`, múltiplas faixas acessíveis no fallback de busca aberta e normalização Unicode (`NFKD`) para consultas acentuadas em PT-BR (`tênis`, `câmera`, `relógio`, etc.).
- **Linguagem simples e sem jargão técnico para o usuário final:** reescritas todas as mensagens de ausência/bloqueio de resultados (`agent_gateway.py`), justificativas e alertas dos cards (`components.py`), página `Como Funciona` e controles de sessão (`app.py`), eliminando termos internos de engenharia (*"candidato(s)"*, *"relaxamento automático"*, IDs de oferta, *"cobertura de evidências"*).
- **Otimização do preview social (`README.md`):** abertura do `README.md` ajustada com título, subtítulo e slogan oficiais para alimentar o preview automático de compartilhamento no Streamlit Community Cloud.

---

## 10. Consultoria de Especialista para Não-Especialistas e Guia Rápido de Decisão (`feat/specialist-advisor-ux`)

- **Tradução automática de finalidade de uso em especificações (Problema 2):**
  - Ampliados os aliases e a resolução multi-contexto de perfis em `catalog_profiles.json` e `catalog_registry.py` para priorizar o perfil mais exigente quando o usuário combina contextos (ex.: *"estudante de computação"* + *"programar"* + *"jogar casualmente"* -> prioriza `16 GB RAM` e `512 GB SSD` em vez de subdimensionar para `8 GB RAM`).
  - Adicionada expansão alternativa de especialista (`_infer_specialist_terms_en`) em `query_builder.py` quando o usuário informa apenas sua necessidade humana sem citar siglas técnicas (ex.: *"modelagem 3D"* -> `16GB RAM RTX SSD`, *"ambiente barulhento"* -> `ANC Bluetooth`, *"design"* em monitor -> `27 inch IPS 4K`).
  - Incluída opção com GPU dedicada (`Lenovo LOQ 15 RTX 4050`) e extração de `profile_context` no Modo Demo (`demo_provider.py`).
- **Explicação conectada ao objetivo e transparência de *trade-offs* (Proposta):**
  - Nos cards de recomendação (`components.py`), os fatos verificados do produto são conectados diretamente ao objetivo pedido (ex.: *"Boa escolha para programar e jogar: já traz 16 GB de RAM e SSD de 512 GB"*) junto de notas honestas de transparência (ex.: alerta sobre placa integrada vs. dedicada ou frete à parte).
- **Redução da fadiga de decisão (Problema 1 e 3):**
  - Adicionada faixa enxuta **"💡 Para decidir sem dúvida"** no topo de `results_panel` comparando a melhor escolha geral (#1) com a alternativa mais econômica aprovada.
- **Agente Conversacional com Function Calling / Tool Use (Sprint 4 — `src/buscai/advisor/agent_tools.py`):**
  - Declaração oficial de ferramentas Gemini (`buscar_catalogo`, `comparar_produtos`, `consultar_ficha_produto`) com fallback determinístico idêntico no Modo Demo (0 consumo de cota) e tratamento nativo de pedidos vagos (*"quero um presente pro meu pai"*).
- **RAG Conversacional / FAQ Técnico do Produto com Trava Anti-Alucinação (Sprint 5 & 6 — `src/buscai/advisor/rag_qa.py`):**
  - Exposição de `aspects` e `short_description` em `RankedOfferSchema`, enriquecimento `getItem` sob demanda no modo ao vivo e trava pré-LLM garantindo que detalhes omitidos pelo vendedor jamais sejam inventados pelo modelo.
  - Painel limpo na tela de resultados (**Tira-Dúvidas do Produto & Comparador**) + gaveta opcional de ficha oficial do anúncio.
- **Explicador LLM ancorado nos fatores reais do ranking + Diagrama consolidado (`docs/ARQUITETURA_TECNICA.md`):**
  - Geração de parecer natural via Gemini estritamente sobre `ScoreBreakdown` e especificações verificadas + suíte automatizada dedicada em `tests/test_rag_and_function_calling.py`.

---

## 11. Workspace Unificado Split-View, Comparador SxS e Vitrine de Produto (`docs/readme-product-showcase`)

- **Workspace Unificado (`~35%` Chat Contínuo + `~65%` Produtos & SxS):** unificadas as páginas `Buscar` e `Recomendações` em uma única tela interativa que preserva o histórico conversacional completo ao lado dos produtos ranqueados, ordenação rápida e filtro de preço.
- **Comparador Visual Lado a Lado (`SxS`) e Alerta de Item Repetido:** tabela comparativa com badges automáticos (`🏆 Melhor nota`, `💰 Mais barato`, economia em `R$`, vantagem em pontos e indicador `≠` nas diferenças técnicas), além de aviso amigável quando o usuário seleciona o mesmo produto nas duas colunas.
- **Reestruturação da Documentação e Vitrine no `README.md`:**
  - Movidos os detalhes de engenharia, variáveis de ambiente, Docker, API B2B e runbooks para a pasta [`docs/`](../docs/) ([`ARQUITETURA_TECNICA.md`](ARQUITETURA_TECNICA.md), [`DEPLOY_DEMO_URL.md`](DEPLOY_DEMO_URL.md), [`RUNBOOK_OPERACIONAL.md`](RUNBOOK_OPERACIONAL.md)).
  - Reescrito o [`README.md`](../README.md) em alto nível e focado no produto (inspirado na estrutura visual do `Altroo`), com banner retrô customizado (`docs/screenshots/banner.svg`) e capturas reais em alta definição das telas do BuscaAI (`docs/screenshots/*.png`).

---

## 12. Câmbio Automático PTAX (24h TTL + Fallback) e Feedback de Etapas em Tempo Real (`feat/ptax-and-live-steps`)

- **Câmbio Automático via PTAX / Banco Central (`src/buscai/pricing/currency.py`):**
  - Implementado `BcbPtaxExchangeRateProvider` consultando a API oficial Olinda PTAX do BCB (`CotacaoDolarPeriodo`) com **cache TTL de `24h` (`86.400 s`) em memória**, *cooldown* contra repetição de timeouts (`300 s`), preservação *stale-while-error* e **fallback transparente** para `FixedEnvExchangeRateProvider` (`USD_BRL_RATE`).
  - Adicionado `CurrencyConverter.peek_rate_info()` garantindo zero chamadas de rede em `GET /v1/health`.
- **Feedback de Etapas em Tempo Real na Busca Ao Vivo (`src/buscai/orchestration/graph.py` & `src/buscai/app/`):**
  - Adicionado callback isolado por `contextvars.ContextVar` (`on_step`) em `SearchOrchestrator.run()` e `ask_agent()` / `ask_product_rag_gateway()`.
  - Criado o componente retrô Web 1.0 `live_step_progress_html` exibindo barra segmentada azul e checklist em tempo real das 5 etapas da busca ao vivo e das 2 etapas do RAG técnico diretamente no balão do assistente.


