"""Prepara o banco do zero: esquema, dados sintéticos, dbt e base de conhecimento.

    python -m db.preparar             # completa o que falta
    python -m db.preparar --recriar   # apaga o arquivo e gera tudo de novo

É o passo de build na Vercel. Qualquer falha (inclusive teste de dados do dbt) sai com erro,
para que uma versão com dados ruins não seja publicada. A API precisa estar parada: o DuckDB
aceita um processo escritor por vez.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from core.db import RAIZ, Banco, caminho_do_arquivo
from core.logging import get_logger, setup_logging
from db.migrate import migrate
from ingestion import indexer, seed

log = get_logger(__name__)


def rodar_dbt(arquivo: Path) -> None:
    tmp = Path(tempfile.gettempdir()) / "altivo-dbt"
    pasta = str(RAIZ / "dbt")
    # Subprocesso: no mesmo processo o dbt deixaria o arquivo aberto com outra configuração.
    r = subprocess.run(
        [sys.executable, "-c", "from dbt.cli.main import cli; cli()", "--quiet", "build",
         "--project-dir", pasta, "--profiles-dir", pasta,
         "--target-path", str(tmp / "target"), "--log-path", str(tmp / "logs")],
        env={**os.environ, "DUCKDB_PATH": str(arquivo)},
    )
    if r.returncode:
        raise SystemExit("dbt build falhou: veja os testes acima")


def preparar(recriar: bool = False) -> None:
    arquivo = caminho_do_arquivo()
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    if recriar:
        arquivo.unlink(missing_ok=True)
        arquivo.with_name(arquivo.name + ".wal").unlink(missing_ok=True)

    db = Banco(arquivo)
    try:
        migrate(db)
        seed.carregar(db, reset=False)
    finally:
        db.close()  # o dbt abre o arquivo por conta própria

    rodar_dbt(arquivo)

    db = Banco(arquivo)
    try:
        indexer.indexar(db)
    finally:
        db.close()
    log.info("banco_pronto", arquivo=str(arquivo), mb=round(arquivo.stat().st_size / 1e6, 1))


if __name__ == "__main__":
    setup_logging()
    ap = argparse.ArgumentParser(prog="python -m db.preparar")
    ap.add_argument("--recriar", action="store_true", help="apaga o banco e gera tudo de novo")
    preparar(ap.parse_args().recriar)
