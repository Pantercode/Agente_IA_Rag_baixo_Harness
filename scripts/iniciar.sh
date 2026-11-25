#!/bin/sh
# Inicialização em produção (Render ou qualquer container): prepara o banco e sobe a API.
# Todas as etapas são idempotentes; rodar de novo a cada deploy é seguro.
set -e

echo "[1/5] migrations"
python -m db.migrate

echo "[2/5] dados sintéticos (só se o banco estiver vazio)"
python -m ingestion seed --keep

echo "[3/5] dbt build"
eval "$(python -m db.dbt_env)"
if [ -x /opt/dbt/bin/dbt ]; then
    (cd dbt && /opt/dbt/bin/dbt build --profiles-dir . --target-path /tmp/dbt-target --log-path /tmp/dbt-logs) \
        || echo "aviso: dbt build falhou; a API sobe mesmo assim"
fi

echo "[4/5] base de conhecimento (incremental)"
python -m ingestion index || echo "aviso: indexação falhou; verifique GEMINI_API_KEY ou use EMBEDDINGS_PROVIDER=fake"

echo "[5/5] API na porta ${PORT:-8000}"
exec uvicorn backend.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips='*'
