"""Runner de migrations SQL idempotente.

Uso: python -m db.migrate
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import psycopg
from psycopg import sql

from core.config import settings
from core.logging import get_logger, setup_logging

log = get_logger(__name__)
MIGRATIONS_DIR = Path(__file__).parent / "migrations"


MIGRATION_PERMISSOES = "005_permissoes.sql"


def _ensure_agent_role(conn: psycopg.Connection) -> bool:
    """Cria/atualiza o papel restrito do agente. Retorna False se o provedor não permitir."""
    exists = conn.execute(
        "SELECT 1 FROM pg_roles WHERE rolname = 'agent_runtime'"
    ).fetchone()
    verb = "ALTER" if exists else "CREATE"
    try:
        conn.execute(
            sql.SQL("{} ROLE agent_runtime LOGIN PASSWORD {}").format(
                sql.SQL(verb), sql.Literal(settings.agent_db_password)
            )
        )
        return True
    except psycopg.errors.InsufficientPrivilege:
        log.warning("sem_permissao_para_criar_papel_agent_runtime",
                    efeito="o agente usará o usuário principal; menor privilégio desativado")
        return bool(exists)


def migrate() -> None:
    setup_logging()
    with psycopg.connect(settings.database_url, autocommit=True) as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS public.schema_migrations (
                   versao text PRIMARY KEY,
                   checksum text NOT NULL,
                   aplicada_em timestamptz NOT NULL DEFAULT now())"""
        )
        tem_papel = _ensure_agent_role(conn)
        aplicadas = {
            r[0]: r[1] for r in conn.execute("SELECT versao, checksum FROM public.schema_migrations")
        }
        for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
            if path.name == MIGRATION_PERMISSOES and not tem_papel:
                log.warning("migration_pulada_sem_papel", arquivo=path.name)
                continue
            body = path.read_text(encoding="utf-8")
            checksum = hashlib.sha256(body.encode()).hexdigest()
            if path.name in aplicadas:
                if aplicadas[path.name] != checksum:
                    log.warning("migration_alterada_apos_aplicada", arquivo=path.name)
                continue
            with conn.transaction():
                conn.execute(body)
                conn.execute(
                    "INSERT INTO public.schema_migrations (versao, checksum) VALUES (%s, %s)",
                    (path.name, checksum),
                )
            log.info("migration_aplicada", arquivo=path.name)
    log.info("migrations_ok")


if __name__ == "__main__":
    migrate()
