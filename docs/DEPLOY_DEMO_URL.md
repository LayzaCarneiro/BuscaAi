# Guia Rápido: Publicar URL de Demonstração (Streamlit Community Cloud)

O repositório já está 100% preparado para gerar uma **URL pública gratuita e permanente (`https://...streamlit.app`)** conectada direto à branch `main` no GitHub, começando no **Modo Demo (zero consumo de cota)** e permitindo ativar a **API Real** quando quiserem.

---

## 1. Subir a URL em 2 minutos (já em Modo Demo por padrão!)

1. Acesse **https://share.streamlit.io** e entre com sua conta do **GitHub**.
2. Clique em **Create app** (canto superior direito) -> **Deploy a public app from GitHub**.
3. Preencha os 3 campos:
   - **Repository:** `LayzaCarneiro/BuscaAi`
   - **Branch:** `main`
   - **Main file path:** `src/buscai/app/app.py`
   - **App URL *(opcional)*:** escolha um nome amigável, ex.: `buscaai-demo` (`https://buscaai-demo.streamlit.app`).
4. Clique em **Deploy!**

> **Pronto!** Mesmo sem configurar nenhuma chave ainda, o site já sobe funcionando no **Modo Demo** (catálogo demonstrativo realista passando pelo grafo real de validação e explicabilidade, consumindo **0 requisições** da eBay e do Gemini).  
> O Streamlit Cloud detecta automaticamente o arquivo leve [`src/buscai/app/requirements.txt`](../src/buscai/app/requirements.txt) (que usa `fastembed` ONNX ~150 MB RAM em vez de PyTorch pesado, cabendo com folga no plano gratuito).

---

## 2. Configurar a Flag e as Chaves (para ligar a API Real quando quiser)

No painel do seu app no Streamlit Cloud, clique em **⋮ (Manage app) -> Settings -> Secrets** e cole o modelo abaixo (baseado em [`src/buscai/app/secrets.toml.example`](../src/buscai/app/secrets.toml.example)) preenchendo suas chaves reais:

```toml
# FLAG GLOBAL DO SITE PÚBLICO:
# "demo"   -> todos os visitantes usam o Mock/Demo (0 consumo de cota)
# "direct" -> todos os visitantes usam a API Real (Gemini + eBay ao vivo)
BUSCAAI_UI_MODE = "demo"

# SENHA DE APRESENTADOR (opcional):
# Permite que VOCÊ ative a API Real apenas na sua aba do navegador durante uma demo,
# enquanto qualquer outra pessoa abrindo a URL continua no Modo Demo!
BUSCAAI_ADMIN_PASSCODE = "escolha_uma_senha_forte"

BUSCAAI_EMBEDDING_BACKEND = "fastembed"
USD_BRL_RATE = "5.50"
USD_BRL_RATE_UPDATED_AT = "2026-11-30"

GEMINI_API_KEY = "SUA_GEMINI_API_KEY"
GEMINI_MODEL = "gemini-3.5-flash-lite"
EBAY_CLIENT_ID = "SEU_EBAY_CLIENT_ID"
EBAY_CLIENT_SECRET = "SEU_EBAY_CLIENT_SECRET"
EBAY_MARKETPLACE_ID = "EBAY_US"
```

Clique em **Save**.

---

## 3. Como alternar entre Mock (Demo) e API Real no dia a dia

Você tem **duas formas** de virar a chave:

### Forma A — Destravar só para você na apresentação (sem gastar cota com visitantes)
1. Mantenha `BUSCAAI_UI_MODE = "demo"` nos Secrets.
2. Abra a URL pública do site e clique na barra discreta no rodapé: **`⚙ Motor atual: Modo Demo (0 consumo de cota)`**.
3. Digite sua **`BUSCAAI_ADMIN_PASSCODE`** e clique em **Ativar API Real**.
4. Somente a **sua sessão do navegador** passa a consultar **Gemini + eBay em tempo real** (e você pode voltar para `Modo Demo` ali mesmo com 1 clique). Todos os demais visitantes continuam no Mock!

### Forma B — Liberar a API Real para todo mundo que acessar o link
1. Vá em **Settings -> Secrets** no Streamlit Cloud.
2. Troque apenas uma linha:
   ```toml
   BUSCAAI_UI_MODE = "direct"
   ```
3. Clique em **Save** — o site passa imediatamente a usar a API Real para todos os acessos (e para voltar ao Mock depois da apresentação, basta devolver para `"demo"`).
