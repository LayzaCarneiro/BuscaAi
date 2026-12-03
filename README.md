<a id="top"></a>

<p align="center">
  <img src="docs/screenshots/banner.svg" width="100%" alt="Capa do BuscaAI — Guia de Compras Inteligente" />
</p>

# BuscaAI

**Busca inteligente. Escolhas melhores.** O **BuscaAI** é um Guia de Compras Inteligente que transforma pedidos em linguagem natural — como *"notebook até R$ 4.500 para programar e jogar casualmente"* — em recomendações reais avaliadas de `0` a `100`, sem anúncios repetidos, sem pegadinhas e com explicações sinceras sobre os pontos fortes e limites de cada opção.

Inspirado na estética clássica dos portais **Web 1.0 dos anos 2000**, o produto une conversa contínua e vitrine interativa lado a lado para que qualquer pessoa encontre, compare e tire dúvidas técnicas antes de comprar, mesmo sem dominar jargões de hardware.

---

## Sumário

- [Tecnologias Utilizadas](#tecnologias-utilizadas)
- [Funcionalidades](#funcionalidades)
- [Arquitetura da Aplicação](#arquitetura-da-aplicação)
- [Estrutura de Pastas](#estrutura-de-pastas)
- [Instalação e Execução](#instalação-e-execução)
- [Documentação Técnica](#documentação-técnica)
- [Contribuidores](#contribuidores)
- [Direitos Autorais](#direitos-autorais)

---

## Tecnologias Utilizadas

![Python](https://img.shields.io/badge/Python_3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Google Gemini](https://img.shields.io/badge/Google_Gemini-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white)
![eBay API](https://img.shields.io/badge/eBay_Browse_API-E53238?style=for-the-badge&logo=ebay&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)

- **Python & FastAPI:** backend assíncrono e API REST B2B com contratos tipados via Pydantic.
- **Streamlit (Portal Web 1.0):** interface retrô responsiva em *Split-View* com chat contínuo e vitrine ao vivo.
- **Google Gemini (NLU, Tool Use & RAG):** interpretação de pedidos em português, chamada de ferramentas e tira-dúvidas ancorado na ficha técnica oficial.
- **Multilingual E5 (`sentence-transformers`):** similaridade semântica e agrupamento inteligente de ofertas repetidas em memória.
- **LangGraph:** orquestração *stateless* das etapas de entendimento, busca, validação por evidência e ranking.
- **eBay Browse API (`EBAY_US`):** catálogo real em tempo real com conversão estimada para `BRL` e checagem de reputação e frete.

---

## Funcionalidades

<table align="center">
  <tr>
    <td align="center" width="50%" valign="top">
      <a href="docs/screenshots/home.png">
        <img src="docs/screenshots/home.png" width="100%" alt="Portal Home do BuscaAI" />
      </a>
      <br /><br />
      <b>🏠 Portal de Busca em Linguagem Natural</b>
      <p align="center">
        Descreva o produto, o objetivo de uso e quanto pretende gastar como falaria com um especialista — ou explore diretamente pelas 7 categorias clássicas do portal.
      </p>
    </td>
    <td align="center" width="50%" valign="top">
      <a href="docs/screenshots/workspace_split.png">
        <img src="docs/screenshots/workspace_split.png" width="100%" alt="Workspace Split-View com Chat Contínuo e Produtos Recomendados" />
      </a>
      <br /><br />
      <b>💬 Chat Contínuo + Ranking Explicável (Split-View)</b>
      <p align="center">
        Converse e refine seu pedido na coluna da esquerda (<code>~35%</code>) enquanto os cards avaliados de <code>0</code> a <code>100</code>, prós, alertas sinceros e filtros de preço atualizam ao vivo à direita (<code>~65%</code>).
      </p>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%" valign="top">
      <a href="docs/screenshots/sxs_comparador.png">
        <img src="docs/screenshots/sxs_comparador.png" width="100%" alt="Comparador Visual Lado a Lado (SxS)" />
      </a>
      <br /><br />
      <b>⚖ Comparador Lado a Lado (SxS) & Tira-Dúvidas</b>
      <p align="center">
        Compare dois produtos lado a lado com destaques visuais de <code>🏆 Melhor nota</code>, <code>💰 Mais barato</code>, diferença em reais e selos <code>≠</code> nos atributos divergentes, além de consultar a ficha oficial sem invenção de dados.
      </p>
    </td>
    <td align="center" width="50%" valign="top">
      <a href="docs/screenshots/como_funciona.png">
        <img src="docs/screenshots/como_funciona.png" width="100%" alt="Tela Como Funciona ilustrada em 4 passos" />
      </a>
      <br /><br />
      <b>🔎 Filtro Sem Pegadinhas & Transparência</b>
      <p align="center">
        Elimina capas avulsas, itens com defeito para retirada de peças e anúncios fora do orçamento, unificando ofertas iguais em um único card claro e objetivo.
      </p>
    </td>
  </tr>
</table>

### Destaques da Experiência

- **Tradução de necessidades reais:** pedidos não técnicos (como *"sou estudante de computação"*, *"trabalho com modelagem 3D"* ou *"estudo em ambiente barulhento"*) são convertidos automaticamente em critérios concretos de hardware e conforto.
- **Honestidade na recomendação:** cada produto exibe tanto os motivos pelos quais atende ao pedido (`✔`) quanto eventuais concessões (`⚖ Ponto de atenção`) e um guia rápido contra fadiga de decisão (`💡 Para decidir sem dúvida`).
- **Tira-Dúvidas Técnico sem chute (RAG):** pergunte detalhes específicos sobre qualquer item recomendado (ex.: *"permite upgrade de SSD?"* ou *"qual a garantia?"*) com resposta extraída exclusivamente da ficha oficial do anúncio.
- **Modo Demo Instantâneo + Modo Catálogo Real:** pode ser testado imediatamente offline com catálogo demonstrativo determinístico (`0` consumo de cota) ou conectado em tempo real às APIs do Gemini e da eBay.

---

## Arquitetura da Aplicação

O BuscaAI separa claramente a experiência conversacional, o motor determinístico de decisão e a camada de integração externa, garantindo que o modelo de linguagem **interprete e explique** sem jamais inventar preços, notas ou especificações técnicas.

1. **Interface & Gateway Conversacional (`src/buscai/app/` & `src/buscai/advisor/`):** apresenta o workspace *Split-View* em Streamlit e gerencia o agente com *Function Calling* (`buscar_catalogo`, `comparar_produtos`, `consultar_ficha_produto`) e o módulo RAG por produto.
2. **Entendimento de Intenção (`src/userintent/`):** extrai categoria, teto de orçamento, marcas exigidas/excluídas, condição e perfil de uso a partir de conversas multi-turno em português.
3. **Busca, Semântica & Validação (`src/buscai/search/`, `semantic/`, `validation/`):** consulta anúncios reais, calcula embeddings `multilingual-e5-small` em memória para agrupar ofertas duplicadas e valida cada candidato contra restrições rígidas.
4. **Reranking Multicritério & API B2B (`src/buscai/ranking/` & `src/buscai/api/`):** pontua produtos e ofertas combinando adequação ao pedido, custo total com frete, estado do item e aprovação do vendedor, expondo também endpoints REST autenticados (`/v1/search`, `/v1/chat`, `/v1/health`).

> Para o diagrama completo do pipeline, tabelas de variáveis de ambiente, endpoints B2B e execução em Docker, consulte [`docs/ARQUITETURA_TECNICA.md`](docs/ARQUITETURA_TECNICA.md).

---

## Estrutura de Pastas

```text
BuscaAi/
├── docs/                       # Documentação técnica, deploy, runbook e screenshots
│   ├── screenshots/            # Capa e capturas reais das telas do produto
│   ├── ARQUITETURA_TECNICA.md  # Arquitetura detalhada, API B2B, Docker e variáveis
│   ├── DEPLOY_DEMO_URL.md      # Guia de publicação no Streamlit Community Cloud
│   └── RUNBOOK_OPERACIONAL.md  # Operação, segurança e resposta a incidentes
├── src/
│   ├── buscai/
│   │   ├── app/                # Portal Web 1.0 em Streamlit (Split-View, SxS, estilos)
│   │   ├── advisor/            # Agente com Function Calling e RAG técnico anti-alucinação
│   │   ├── api/                # API HTTP REST FastAPI (/v1/health, /v1/search, /v1/chat)
│   │   ├── orchestration/      # Grafo stateless LangGraph do fluxo ponta a ponta
│   │   ├── search/             # Planejamento de queries e integração eBay Browse API
│   │   ├── semantic/           # Embeddings E5 em memória e deduplicação de ofertas
│   │   ├── validation/         # Validação por evidências e relaxamento controlado
│   │   └── ranking/            # Cálculo determinístico de scores (0–100) e explicações
│   └── userintent/             # Schemas e extração estruturada de intenção em PT-BR
├── scripts/                    # Utilitários CLI de busca E2E, preload e benchmarks
├── postman/                    # Coleção Postman dos endpoints da API
└── tests/                      # Suíte automatizada de testes unitários, UI e contratos
```

---

## Instalação e Execução

### 1. Clonar o repositório e instalar dependências

```bash
git clone https://github.com/LayzaCarneiro/BuscaAi.git
cd BuscaAi

python3 -m venv .venv
source .venv/bin/activate   # No Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -U pip
pip install -e ".[dev,semantic,ui]"
```

### 2. Executar o Portal Web (Modo Demo imediato)

Você pode abrir e testar toda a experiência visual imediatamente — sem precisar configurar chaves externas:

```bash
streamlit run src/buscai/app/app.py
```

### 3. Conectar ao Catálogo Real (Opcional)

Para buscar ofertas ao vivo na **eBay Browse API** com **Google Gemini**, copie o arquivo de exemplo e preencha suas credenciais locais:

```bash
cp .env.example .env
# Preencha GEMINI_API_KEY, EBAY_CLIENT_ID e EBAY_CLIENT_SECRET no arquivo .env
streamlit run src/buscai/app/app.py
```

---

## Documentação Técnica

| Documento | Conteúdo |
| :--- | :--- |
| [`docs/ARQUITETURA_TECNICA.md`](docs/ARQUITETURA_TECNICA.md) | Pipeline semântico detalhado, diagrama Mermaid, API FastAPI B2B, Docker, todas as variáveis de ambiente e testes |
| [`docs/DEPLOY_DEMO_URL.md`](docs/DEPLOY_DEMO_URL.md) | Passo a passo para publicar URL pública no Streamlit Community Cloud com proteção de cota |
| [`docs/RUNBOOK_OPERACIONAL.md`](docs/RUNBOOK_OPERACIONAL.md) | Procedimentos operacionais, rotação de segredos, memória e diagnóstico de produção |
| [`docs/MELHORIAS_E_ATUALIZACOES.md`](docs/MELHORIAS_E_ATUALIZACOES.md) | Registro das evoluções de UX, ranking, RAG e arquitetura |

---

## Contribuidores

<a href="https://github.com/LayzaCarneiro/BuscaAi/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=LayzaCarneiro/BuscaAi" alt="Contribuidores do BuscaAI" />
</a>

Projeto desenvolvido por **Layza, Erley, Gustavo, Jonas e Waldeney**.

---

## Direitos Autorais

**© Layza, Erley, Gustavo, Jonas e Waldeney - All rights reserved**

<p align="right">(<a href="#top">voltar ao topo</a>)</p>
