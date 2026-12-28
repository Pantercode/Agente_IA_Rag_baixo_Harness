# Imagem única para rodar localmente: compila o frontend, gera o banco DuckDB e serve tudo
# pela FastAPI. A produção roda na Vercel (vercel.json) e não usa este arquivo.

FROM node:20-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY . .
RUN pip install -e ".[dev]"
COPY --from=web /web/dist /app/frontend/dist
RUN useradd --create-home --uid 1000 app && mkdir -p data && chown -R app /app
USER app
EXPOSE 8000
# Completa o banco se ele ainda não existir no volume e sobe a API.
CMD ["sh", "-c", "python -m db.preparar && exec uvicorn backend.main:app --host 0.0.0.0 --port 8000"]
