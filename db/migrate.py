"""Cria o esquema do DuckDB. Idempotente.

Uso: python -m db.migrate
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from core.db import Banco, caminho_do_arquivo
from core.logging import get_logger, setup_logging

log = get_logger(__name__)
MIGRATIONS_DIR = Path(__file__).parent / "migrations"


def migrate(db: Banco) -> None:
    with db.connection(escrita=True) as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS main.schema_migrations (
                   versao VARCHAR PRIMARY KEY, checksum VARCHAR NOT NULL,
                   aplicada_em TIMESTAMPTZ NOT NULL DEFAULT now())"""
        )
        aplicadas = {r["versao"]: r["checksum"] for r in
                     conn.execute("SELECT versao, checksum FROM main.schema_migrations")}
    for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
        body = path.read_text(encoding="utf-8")
        checksum = hashlib.sha256(body.encode()).hexdigest()
        if path.name in aplicadas:
            if aplicadas[path.name] != checksum:
                log.warning("migration_alterada_apos_aplicada", arquivo=path.name)
            continue
        with db.connection(escrita=True) as conn:
            conn.execute(body)
            conn.execute("INSERT INTO main.schema_migrations (versao, checksum) VALUES (?, ?)", (path.name, checksum))
        log.info("migration_aplicada", arquivo=path.name)


if __name__ == "__main__":
    setup_logging()
    caminho_do_arquivo().parent.mkdir(parents=True, exist_ok=True)
    _db = Banco(caminho_do_arquivo())
    migrate(_db)
    _db.close()
