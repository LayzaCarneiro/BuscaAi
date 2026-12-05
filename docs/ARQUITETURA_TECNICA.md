# Arquitetura Técnica e Referência da API — BuscaAI

> Documentação técnica detalhada do pipeline semântico, API HTTP B2B, variáveis de ambiente, empacotamento Docker, testes e limites operacionais do **BuscaAI**. Para a visão geral do produto e guia rápido, volte ao [`README.md`](../README.md).

---

## Sumário

- [1. Pipeline Semântico e Módulos Internos](#1-pipeline-semântico-e-módulos-internos)
- [2. Categorias Especialistas e Busca Aberta](#2-categorias-especialistas-e-busca-aberta)
- [3. Versão Python e Stack de Dependências](#3-versão-python-e-stack-de-dependências)
- [4. Configuração Completa e Execução da API B2B](#4-configuração-completa-e-execução-da-api-b2b)
- [5. Execução em Contêiner (Docker)](#5-execução-em-contêiner-docker)
- [6. Referência de Variáveis de Ambiente](#6-referência-de-variáveis-de-ambiente)
- [7. Endpoints HTTP, Autenticação e Health Check](#7-endpoints-http-autenticação-e-health-check)
- [8. Testes Automatizados e Qualidade](#8-testes-automatizados-e-qualidade)
- [9. Limitações Operacionais e Escalabilidade Horizontal](#9-limitações-operacionais-e-escalabilidade-horizontal)

---

## 1. Pipeline Semântico e Módulos Internos

- **Extração de intenção (`src/userintent/`):** interpretação single-turn e multi-turn em PT-BR com Google GenAI SDK (`gemini-3.5-flash-lite` configurável), schemas Pydantic (`UserIntent`, `PriceConstraint`), reconciliação determinística de dispensa/exclusão (`reconcile_negation_and_waiver`) e retries com backoff/jitter nativos.
- **Construção determinística de consultas (`src/buscai/search/query_builder.py`):** tradução controlada de categorias, objetivos de uso não técnicos (ex.: *modelagem 3D*, *programar e jogar casualmente*, *ambiente barulhento*), marcas, especificações e restrições de orçamento (`BRL`/`USD`) para consultas EN-US na eBay Browse API (`EBAY_US`).
- **Integração com eBay Browse API (`EbayLiveBackend`, `EbayOAuthClient`, `QuotaGuard`):** OAuth 2.0 `client_credentials` exclusivamente em memória com renovação antecipada (`120 s`), consultas a `item_summary/search` e `getItem` seletivo, backoff exponencial com respeito a `Retry-After` e controle de cota diária (`5.000` chamadas/dia por padrão).
- **Conversão estimada USD/BRL (`CurrencyConverter`, `BcbPtaxExchangeRateProvider`):** consulta automática à API pública PTAX do Banco Central do Brasil (`CotacaoDolarPeriodo`) com **cache TTL de 24h (`86.400 s`) em memória**, *cooldown* de falhas, preservação *stale-while-error* e **fallback transparente** para `FixedEnvExchangeRateProvider` (`USD_BRL_RATE`), mantendo cálculos exatos em `Decimal` e `is_estimate=True`.
- **Motor semântico e deduplicação em memória (`src/buscai/semantic/`):** embeddings `float32` L2-normalizados (`384` dimensões) via `SentenceTransformerEmbeddingProvider` (`intfloat/multilingual-e5-small`), deduplicação híbrida conservadora que preserva variantes distintas de capacidade/tela e agrupa anúncios equivalentes em `DuplicateGroup`, sem persistência em disco.
- **Validação por evidências e relaxamento (`src/buscai/validation/`):** distinção rígida entre *hard constraints* (orçamento máximo, categoria, marca exigida/excluída, condição funcional) e *soft preferences*, detecção de contradições entre título e `aspects`, enriquecimento seletivo via `getItem` e relaxamento controlado apenas de preferências flexíveis.
- **Reranking multicritério e explicabilidade (`src/buscai/ranking/`):** ordenação determinística em dois níveis (grupos de produtos e ofertas individuais), fator de confiança por cobertura de evidências e justificativas em PT-BR ancoradas apenas em fatos observados.
- **Orquestração stateless (`src/buscai/orchestration/`):** grafo `StateGraph` (LangGraph) compilado com `checkpointer=None` e `store=None`, bloqueando variáveis de tracing externo (`LANGSMITH_TRACING`, `LANGCHAIN_TRACING_V2`, etc.) em runtime.
- **Agente Orquestrador com Function Calling e RAG Técnico Anti-Alucinação (`src/buscai/advisor/`):**
  - *Tool Use* estruturado (`buscar_catalogo`, `comparar_produtos` e `consultar_ficha_produto`) com paridade determinística no Modo Demo.
  - **Tira-Dúvidas Técnico por produto (RAG):** responde perguntas específicas usando exclusivamente os `localizedAspects` e `short_description` oficiais do item selecionado, com trava pré-LLM contra invenção de dados técnicos ausentes.
  - **Explicador Ancorado:** sintetiza pareceres em linguagem simples respeitando os scores matemáticos reais e destacando *trade-offs* honestos.
- **Workspace Unificado Split-View em Streamlit (`src/buscai/app/`):** interface inspirada na Web 1.0 dos anos 2000 com Chat contínuo à esquerda (`~35%`), **feedback de etapas em tempo real na busca Ao Vivo** (barra de progresso retrô + checklist vivo por estágio do grafo) e Produtos Ranqueados + Comparador Lado a Lado (`SxS`) + RAG Técnico ao vivo à direita (`~65%`), operando nos modos `demo`, `direct` ou `api`.
- **API HTTP B2B FastAPI (`src/buscai/api/`):** endpoints `GET /v1/health`, `POST /v1/search` e `POST /v1/chat`, autenticação `X-API-Key` em tempo constante (`secrets.compare_digest`), rate limiter por cliente em memória (`HMAC-SHA256`), limite global de corpo HTTP (`413`), cabeçalhos defensivos (`nosniff`, `DENY`, `no-referrer`, `no-store`) e logs JSON sanitizados por allowlist.

```mermaid
flowchart TD
    U["Usuário no Streamlit / API (Texto Livre em PT-BR)"] --> A["1. Agente Orquestrador & NLU (Gemini Function Calling + Structured Outputs)"]
    A -->|"Consulta vaga"| U
    A -->|"Tool: comparar_produtos / consultar_ficha_produto"| R["RAG Técnico do Item (Ficha Oficial s/ Alucinação) & Comparador SxS"]
    R --> U
    A -->|"Extrai Filtros Rígidos"| F[("Filtros Matemáticos: Preço, Categoria, Condição")]
    A -->|"Extrai Intenção"| E["2. Modelo de Embeddings (multilingual-e5-small / FastEmbed)"]
    F --> H["3. Busca Híbrida em Tempo Real (eBay Browse API + Vetores L2 em Memória + Dedup)"]
    E --> H
    H -->|"Candidatos validados por evidência"| M["4. Motor de Re-ranking Multicritério (Preço, Frete, Vendedor e Match)"]
    M -->|"Top Produtos + Fatores Objetivos"| X["5. Explicador Transparente (Parecer Ancorado + Trade-offs Honestos)"]
    X -->|"Resultado Final + Justificativa"| U
```

---

## 2. Categorias Especialistas e Busca Aberta

O BuscaAI opera em modelo híbrido:
- **4 Categorias Especialistas (`src/buscai/catalog_profiles.json`):** contam com extração estruturada profunda de hardware (`RAM`, `SSD`, `Hz`, resolução, painel, `ANC`, polegadas), tradução automática de objetivos leigos (ex.: *modelagem 3D* -> `16 GB RAM` + GPU dedicada) e pesos calibrados por perfil.
- **Busca Aberta Universal (qualquer produto da eBay):** consultas fora das 4 categorias especialistas (ex.: *cafeteira expresso*, *teclado mecânico*, *câmera*, *GTA 6*, *barraca de camping*, *mochila*) são traduzidas para EN-US via `search_query_en` / vocabulário determinístico e passam por validação universal (orçamento em `BRL`, marca exigida/excluída, condição funcional, bloqueio automático de capas/acessórios avulsos), deduplicação semântica E5 e reranking multicritério.

| Categorias Especialistas (`catalog_profiles.json`) | Perfis de Utilização (`profile_id`) |
| :--- | :--- |
| **Notebooks** (`notebook`) | `best_value` — equilíbrio entre especificações, adequação e custo |
| **Smartphones** (`smartphone`) | `best_performance` — prioriza desempenho e especificações comprovadas |
| **Monitores** (`monitor`) | `lowest_price` — prioriza menor custo total sem assumir frete desconhecido |
| **Headphones** (`fone de ouvido`) | `professional_use` — prioriza requisitos técnicos e reputação |
| *(+ Busca Aberta em qualquer categoria eBay)* | `study` — equilibra custo, especificações e portabilidade por categoria |
| | `everyday_use` — equilíbrio prático entre condição, vendedor e custo |

---

## 3. Versão Python e Stack de Dependências

- **Versão Python suportada:** `>= 3.11` (`pyproject.toml`).
- **Versão recomendada para produção/contêiner:** **Python `3.13`** (`python:3.13-slim`), alinhada a `[tool.mypy] python_version = "3.13"`, com suporte maduro de wheels para PyTorch, NumPy e Sentence Transformers.

| Componente | Especificação (`pyproject.toml`) | Papel |
|---|---|---|
| FastAPI + Uvicorn | `fastapi>=0.115,<1`, `uvicorn>=0.34,<1` | Camada HTTP REST B2B |
| Pydantic | `pydantic>=2.10,<3` | Schemas imutáveis (`extra="forbid"`) e `Settings` |
| LangGraph | `langgraph>=1.2,<2` | Orquestração `StateGraph` sem persistência |
| Google GenAI SDK | `google-genai>=1.0,<2` | Extração estruturada de intenção, Tool Use e RAG |
| HTTPX | `httpx>=0.28,<1` | Cliente HTTP para eBay OAuth e Browse API |
| NumPy | `numpy>=2,<3` | Similaridade de cosseno e normalização L2 em memória |
| Python-dotenv | `python-dotenv>=1.0,<2` | Suporte opcional a `.env` local |
| Extra `[semantic]` | `sentence-transformers>=3,<6` | Execução local real de `intfloat/multilingual-e5-small` |
| Extra `[ui]` | `streamlit>=1.40,<2` | Interface Web Split-View |
| Extra `[dev]` | `pytest`, `pytest-cov`, `ruff`, `mypy` | Testes, cobertura e análise estática |

---

## 4. Configuração Completa e Execução da API B2B

### Pré-requisitos de Produção

- **Python `>= 3.11`** (recomendado **Python `3.13`** em produção).
- **Memória RAM:** recomendado **`>= 4 GB` por réplica** (o modelo `intfloat/multilingual-e5-small` via PyTorch consome cerca de `1.3–1.6 GB` RSS em memória).
- **Credenciais externas:** chave ativa da **Google Gemini API** (`GEMINI_API_KEY`) e credenciais OAuth de produção da **eBay Browse API** (`EBAY_CLIENT_ID`, `EBAY_CLIENT_SECRET`).
- **Chaves B2B da API:** defina uma ou mais chaves próprias em `BUSCAAI_API_KEYS` (valores placeholder são recusados).

### Instalação Reproduzível (com hashes SHA-256)

```bash
pip install --require-hashes --no-deps -r requirements.lock
pip install --no-deps --no-build-isolation .
```

### Pré-carregar e Verificar o Modelo E5 Localmente

```bash
python scripts/preload_embedding_model.py

# Validar usando somente cache local já baixado:
BUSCAAI_EMBEDDING_LOCAL_FILES_ONLY=true python scripts/preload_embedding_model.py
```

### Iniciar a API FastAPI Localmente

**macOS / Linux:**
```bash
PYTHONPATH=src uvicorn buscai.api.app:app --env-file .env --host 127.0.0.1 --port 8000 --workers 1
```

**Windows PowerShell:**
```powershell
$env:PYTHONPATH = "src"
uvicorn buscai.api.app:app --env-file .env --host 127.0.0.1 --port 8000 --workers 1
```

- **Swagger UI:** `http://127.0.0.1:8000/docs`
- **OpenAPI JSON:** `http://127.0.0.1:8000/openapi.json`

### Modos de Operação da Interface (`BUSCAAI_UI_MODE`)

- `auto` *(padrão)*: usa `api` se `BUSCAAI_API_URL` estiver definida, `direct` se `GEMINI_API_KEY` + `EBAY_CLIENT_ID`/`EBAY_CLIENT_SECRET` forem válidas no `.env`, ou `demo` caso contrário.
- `api`: consome `POST /v1/chat` da API FastAPI autenticando com `BUSCAAI_UI_API_KEY` (ou `BUSCAAI_API_KEYS`).
- `direct`: executa `SearchOrchestrator` diretamente em memória no processo Python.
- `demo`: modo offline determinístico com catálogo sintético passando pelo pipeline real de deduplicação, validação por evidências e reranking explicável (0 consumo de cota externa).

### CLI Ponta a Ponta (Terminal)

```bash
# Modo demo offline (sem chaves externas)
python scripts/run_e2e_search.py --demo "notebook para programar até 4500 reais" --show-offers

# Modo real (requer GEMINI_API_KEY, EBAY_CLIENT_ID e EBAY_CLIENT_SECRET no .env)
python scripts/run_e2e_search.py "fone bluetooth com ANC" --profile best_value --top 3
```

---

## 5. Execução em Contêiner (Docker)

O projeto fornece [`Dockerfile`](../Dockerfile), [`.dockerignore`](../.dockerignore) e [`.env.production.example`](../.env.production.example) preparados para implantação reproduzível:

- Base **`python:3.13-slim`** com usuário não privilegiado (`appuser`).
- Dependências instaladas via `requirements.lock` (`--require-hashes --no-deps`).
- Pré-download dos pesos `intfloat/multilingual-e5-small` durante o `docker build` em `/opt/buscai/model_cache` (sem incluir segredos ou `.env` na imagem).
- Execução em **`--workers 1`** com `BUSCAAI_EMBEDDING_PRELOAD=true` e `BUSCAAI_EMBEDDING_LOCAL_FILES_ONLY=true`.

```bash
# Construir imagem (sem segredos)
docker build -t buscai-api:latest .

# Executar injetando variáveis em runtime via gestor de segredos ou --env-file privado
docker run --rm -p 8000:8000 --memory=4g --cpus=4 --env-file .env.production.local buscai-api:latest
```

---

## 6. Referência de Variáveis de Ambiente

| Variável | Obrigatória (API) | Padrão | Descrição |
|---|---|---|---|
| `GEMINI_API_KEY` | **Sim** | — | Chave da API Google Gemini (placeholders rejeitados) |
| `GEMINI_MODEL` | Não | `gemini-3.5-flash-lite` | Modelo Gemini para extração de `UserIntent`, Tool Use e RAG |
| `EBAY_CLIENT_ID` | **Sim** | — | Client ID OAuth da eBay Browse API (`EBAY_US`) |
| `EBAY_CLIENT_SECRET` | **Sim** | — | Client Secret OAuth da eBay Browse API |
| `EBAY_MARKETPLACE_ID` | Não | `EBAY_US` | Marketplace alvo da eBay |
| `EBAY_DAILY_QUOTA_LIMIT` | Não | `5000` | Limite diário local ao processo para chamadas eBay |
| `BUSCAAI_API_KEYS` | **Sim** | — | Chaves B2B separadas por vírgula (`X-API-Key`; placeholders rejeitados) |
| `BUSCAAI_UI_MODE` | Não | `auto` | Modo da UI Streamlit (`auto`, `demo`, `direct`, `api`) |
| `BUSCAAI_ADMIN_PASSCODE` | Não | — | Senha opcional na UI para destravar chave real em apresentações |
| `BUSCAAI_PTAX_ENABLED` | Não | `true` | Ativa consulta automática à API PTAX do Banco Central no modo real |
| `BUSCAAI_PTAX_TTL_SECONDS` | Não | `86400` | TTL em memória da cotação PTAX em segundos (`86400` = `24h`) |
| `BUSCAAI_PTAX_TIMEOUT_SECONDS` | Não | `3.5` | Timeout HTTP máximo (s) na consulta ao Banco Central |
| `USD_BRL_RATE` | Não *(fallback)* | `5.50` | Taxa de contingência USD -> BRL caso PTAX esteja offline (`is_estimate=True`) |
| `USD_BRL_RATE_UPDATED_AT` | Não *(rec.)* | `unknown` | Data/identificador de atualização da taxa cambial |
| `USD_BRL_RATE_SOURCE` | Não | `env_fixed_rate` | Fonte declarada da taxa cambial |
| `BUSCAAI_EMBEDDING_MODEL` | Não | `intfloat/multilingual-e5-small` | Modelo HuggingFace de embeddings |
| `BUSCAAI_EMBEDDING_BACKEND` | Não | `sentence_transformers` | Backend (`sentence_transformers` ou `fastembed`) |
| `BUSCAAI_EMBEDDING_BATCH_SIZE` | Não | `32` | Tamanho de lote (`1..256`) |
| `BUSCAAI_EMBEDDING_PRELOAD` | Não *(prod=`true`)* | `false` | Pré-carrega pesos no startup |
| `BUSCAAI_EMBEDDING_LOCAL_FILES_ONLY` | Não *(prod=`true`)* | `false` | Exige cache local sem rede ao HuggingFace Hub |
| `BUSCAAI_EMBEDDING_CACHE_DIR` | Não | `None` | Diretório explícito de cache de modelos |
| `BUSCAAI_DEDUP_PROBABLE_THRESHOLD` | Não | `0.86` | Limiar superior de similaridade na deduplicação |
| `BUSCAAI_DEDUP_SIMILAR_THRESHOLD` | Não | `0.68` | Limiar inferior de similaridade na deduplicação |
| `BUSCAAI_MAX_REQUEST_BODY_BYTES` | Não | `65536` | Limite máximo de corpo HTTP em bytes (`1024..1048576`) |
| `BUSCAAI_RATE_LIMIT_PER_MINUTE` | Não | `30` | Limite de requisições por cliente por janela |
| `BUSCAAI_RATE_LIMIT_WINDOW_SECONDS` | Não | `60` | Duração da janela deslizante em segundos |
| `BUSCAAI_SEARCH_DEFAULT_LIMIT` | Não | `10` | Limite padrão de grupos retornados (`1..50`) |
| `BUSCAAI_SEARCH_MAX_LIMIT` | Não | `20` | Limite máximo de grupos retornados (`1..50`) |
| `BUSCAAI_CHAT_MAX_HISTORY_MESSAGES` | Não | `12` | Máximo de turnos no histórico do `/v1/chat` |
| `BUSCAAI_CHAT_MAX_MESSAGE_CHARS` | Não | `500` | Limite de caracteres por mensagem |
| `BUSCAAI_CHAT_MAX_HISTORY_TOTAL_CHARS` | Não | `4000` | Limite total de caracteres do histórico |
| `BUSCAAI_LOG_LEVEL` | Não | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` ou `CRITICAL` |

---

## 7. Endpoints HTTP, Autenticação e Health Check

- **Autenticação B2B (`X-API-Key`):** os endpoints `POST /v1/search` e `POST /v1/chat` exigem o header `X-API-Key` válido (comparação em tempo constante via `secrets.compare_digest` contra `BUSCAAI_API_KEYS`).
- **Rate Limiting e Proteção de Payload:** controle por cliente em memória (identificado via `HMAC-SHA256`), retornando **HTTP `429`** com `Retry-After` ao exceder `BUSCAAI_RATE_LIMIT_PER_MINUTE`, e **HTTP `413`** (`payload_too_large`) ao exceder `BUSCAAI_MAX_REQUEST_BODY_BYTES`.
- **`GET /v1/health`:** endpoint público de *liveness* e *readiness*:
  - **Liveness:** retorna `"liveness": "alive"` enquanto o processo HTTP responde.
  - **Readiness:** verifica 4 componentes obrigatórios (`api_auth`, `search_orchestrator`, `embeddings`, `tracing_policy`) e 1 opcional (`exchange_rate`), retornando **HTTP `200`** (`ready`) ou **HTTP `503`** (`not_ready`) sem realizar chamadas externas.
- **`POST /v1/search`:** busca estruturada por consulta em linguagem natural, orçamento opcional em `BRL`, filtro por `profile_id` e limite de grupos.
- **`POST /v1/chat`:** busca conversacional multi-turn com histórico sanitizado do usuário/assistente (sem retenção em disco nem envio de listagens eBay no contexto).
- **Coleção Postman:** [`postman/BUSCAAI.postman_collection.json`](../postman/BUSCAAI.postman_collection.json).

---

## 8. Testes Automatizados e Qualidade

```bash
# Suíte offline completa (sem chamadas externas nem modelo pesado)
pytest -p no:cacheprovider -m "not ebay_live and not semantic_real" -q

# Testes com o modelo real intfloat/multilingual-e5-small (cache local)
pytest -p no:cacheprovider -v -m semantic_real

# Análise estática e integridade do ambiente
ruff check --no-cache src tests scripts
mypy src
pip check
```

> Os testes contra APIs externas (`-m gemini_live` e `-m ebay_live`) são **opt-in** e ficam desativados por padrão (exigem `RUN_GEMINI_INTEGRATION_TESTS=1` ou `RUN_EBAY_INTEGRATION_TESTS=1`).
>
> Consulte [`RUNBOOK_OPERACIONAL.md`](RUNBOOK_OPERACIONAL.md) para rotação de chaves, diagnóstico de memória e resposta a incidentes, e [`DEPLOY_DEMO_URL.md`](DEPLOY_DEMO_URL.md) para publicação no Streamlit Community Cloud.

---

## 9. Limitações Operacionais e Escalabilidade Horizontal

1. **Consumo de memória por worker (~`1.5–1.6 GB` RSS):** cada processo que carrega `intfloat/multilingual-e5-small` via `torch` consome cerca de `1.2–1.3 GB` adicionais de RAM (`>= 4 GB RAM` recomendados por réplica com `--workers 1`).
2. **Contenção de CPU em alta concorrência (CPU-only):** em ambiente exclusivamente CPU, múltiplas requisições simultâneas concorrem pelo paralelismo interno do PyTorch na inferência E5; recomenda-se calibrar `OMP_NUM_THREADS` e `TORCH_NUM_THREADS` no hardware alvo.
3. **Estado local ao processo (`InMemoryRateLimiter` e `QuotaGuard`):** por restrição arquitetural (sem Redis ou banco de dados), contadores de rate limit e cota diária eBay não são compartilhados entre múltiplas réplicas; em deploys com mais de 1 réplica, o limite `EBAY_DAILY_QUOTA_LIMIT` deve ser dividido entre as réplicas.
4. **Cache cambial local ao processo (`BcbPtaxExchangeRateProvider`):** a cotação PTAX do Banco Central é renovada automaticamente a cada `24h` em memória por réplica, caindo para `USD_BRL_RATE` caso a rede ao BCB esteja bloqueada no ambiente.
5. **Observabilidade por logs JSON:** a aplicação emite logs estruturados em `stdout`, sem endpoint nativo `/metrics` (Prometheus); métricas agregadas devem ser extraídas no coletor de logs da infraestrutura.
