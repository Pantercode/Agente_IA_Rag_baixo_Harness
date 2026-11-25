# Imagem única para API, ingestão, evals e testes.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

ARG EXTRAS="dev,evals"
COPY pyproject.toml README.md ./
COPY core core
COPY domain domain
COPY agent agent
COPY backend backend
COPY ingestion ingestion
COPY db db
COPY evals evals
# Editável: o código montado em /app (docker compose, modo dev) é o que roda.
RUN pip install -e ".[${EXTRAS}]"

COPY . .

RUN useradd --create-home --uid 1000 app && chown -R app /app
USER app

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')" || exit 1

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
