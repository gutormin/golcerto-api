# GolCerto 2026 — Deploy no Render

## Como fazer o deploy

### 1. Suba este projeto no GitHub
- Crie um repositório novo no GitHub chamado `golcerto-api`
- Faça upload de todos os arquivos desta pasta

### 2. Conecte no Render
- Acesse render.com e clique em "New Web Service"
- Conecte seu repositório GitHub `golcerto-api`
- Configurações:
  - **Build Command:** `pip install -r requirements.txt`
  - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
  - **Environment:** Python 3

### 3. Variáveis de ambiente
Adicione no painel do Render:
- `FOOTBALL_API_KEY` = f46a04e1ac2ab82fea1d86863cac337b

### 4. Pronto!
Sua URL será algo como: `https://golcerto-api.onrender.com`

Substitua `localhost:8002` por essa URL no arquivo HTML do PWA.
