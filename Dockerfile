# Imagem única: compila o frontend e serve front + API pela FastAPI.
# Local (docker compose) e produção (Render) usam este mesmo arquivo.

# ---------- frontend
FROM node:25-alpine AS web
WORKDIR /web
COPY frontend/package.json ./
RUN npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---------- app
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# dbt num venv separado, para não brigar com as dependências do app.
RUN python -m venv /opt/dbt && /opt/dbt/bin/pip install "dbt-postgres~=1.9.0"

# Extras opcionais: o compose passa "dev,evals"; em produção fica vazio (imagem menor).
ARG EXTRAS=""
COPY pyproject.toml README.md ./
COPY core core
COPY domain domain
COPY agent agent
COPY backend backend
COPY ingestion ingestion
COPY db db
COPY evals evals
# Editável: no modo dev o código montado em /app é o que roda.
RUN pip install -e ".${EXTRAS:+[$EXTRAS]}"

COPY . .
COPY --from=web /web/dist /app/frontend/dist

RUN useradd --create-home --uid 1000 app && chown -R app /app
USER app

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://localhost:{os.getenv(\"PORT\", \"8000\")}/api/health')" || exit 1

CMD ["sh", "scripts/iniciar.sh"]
