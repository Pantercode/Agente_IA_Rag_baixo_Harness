"""Acesso ao DuckDB: um arquivo, uma conexão por processo, um cursor por transação.

O DuckDB roda dentro do próprio processo da API, então não há servidor nem pool de rede.
Leituras são concorrentes (MVCC). Escritas passam por uma trava, porque duas transações que
alteram a mesma linha ao mesmo tempo fazem a segunda falhar.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import threading
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Any

import duckdb

from core.config import settings
from core.logging import get_logger

log = get_logger(__name__)
RAIZ = Path(__file__).resolve().parent.parent
FUSO = "America/Sao_Paulo"
_NOMEADO = re.compile(r"\$([a-z_]\w*)")


class Resultado:
    """Linhas já lidas, como dicionários. Colunas JSON chegam decodificadas."""

    def __init__(self, cur: duckdb.DuckDBPyConnection) -> None:
        colunas = [(d[0], str(d[1]) == "JSON") for d in cur.description or []]
        self._linhas = [
            {nome: json.loads(v) if eh_json and v is not None else v
             for (nome, eh_json), v in zip(colunas, linha, strict=True)}
            for linha in cur.fetchall()
        ]

    def fetchone(self) -> dict | None:
        return self._linhas[0] if self._linhas else None

    def fetchall(self) -> list[dict]:
        return self._linhas

    def __iter__(self) -> Iterator[dict]:
        return iter(self._linhas)


class Conexao:
    """Uma transação. Parâmetros: `?` com sequência ou `$nome` com dicionário."""

    def __init__(self, cur: duckdb.DuckDBPyConnection) -> None:
        self._cur = cur

    def execute(self, sql: str, params: Sequence[Any] | dict[str, Any] | None = None) -> Resultado:
        if isinstance(params, dict):
            # O DuckDB recusa parâmetro que a consulta não usa.
            usados = set(_NOMEADO.findall(sql))
            params = {k: v for k, v in params.items() if k in usados}
        self._cur.execute(sql, params or None)
        return Resultado(self._cur)

    def inserir(self, sql: str, linhas: Sequence[Sequence[Any]], lote: int = 200) -> None:
        """INSERT de várias linhas por comando. `sql` termina em `VALUES (?, ...)`.

        Num banco colunar, isso é bem mais rápido que um INSERT por linha (executemany).
        """
        inicio, marcadores = sql.rsplit("VALUES", 1)
        for i in range(0, len(linhas), lote):
            bloco = linhas[i : i + lote]
            self._cur.execute(f"{inicio}VALUES {', '.join([marcadores] * len(bloco))}",
                              [v for linha in bloco for v in linha])


class Banco:
    def __init__(self, caminho: str | Path) -> None:
        self.caminho = str(caminho)
        self._con = duckdb.connect(self.caminho)
        # Depois de conectar, não em `config=`: ali a extensão icu embutida ainda não carregou e o
        # DuckDB tenta baixá-la, o que derruba a API em disco somente leitura (Vercel).
        self._con.execute(f"SET GLOBAL TimeZone = '{FUSO}'")
        self._escrita = threading.Lock()

    @contextmanager
    def connection(self, *, escrita: bool = False) -> Iterator[Conexao]:
        """Transação: confirma ao sair, desfaz se houver exceção.

        `escrita=True` serializa com as outras escritas do processo. A trava é obtida antes do
        BEGIN: assim a transação já enxerga o que a anterior confirmou (a fila depende disso).
        """
        if escrita:
            self._escrita.acquire()
        try:
            cur = self._con.cursor()
            try:
                cur.execute("BEGIN")
                try:
                    yield Conexao(cur)
                except BaseException:
                    cur.execute("ROLLBACK")
                    raise
                cur.execute("COMMIT")
            finally:
                cur.close()
        finally:
            if escrita:
                self._escrita.release()

    def close(self) -> None:
        self._con.close()


def caminho_do_arquivo() -> Path:
    """Arquivo gerado por `python -m db.preparar`."""
    p = Path(settings.duckdb_path)
    return p if p.is_absolute() else RAIZ / p


def _caminho_gravavel() -> Path:
    """Na Vercel o código fica em disco somente leitura: trabalha numa cópia em /tmp.

    Essa cópia vive enquanto a instância viver. Ver docs/DEPLOY_VERCEL.md.
    """
    origem = caminho_do_arquivo()
    if not origem.exists():
        raise RuntimeError(f"Banco não encontrado em {origem}. Rode: python -m db.preparar")
    if os.access(origem, os.W_OK) and os.access(origem.parent, os.W_OK):
        return origem
    destino = Path(tempfile.gettempdir()) / origem.name
    if not destino.exists():
        parcial = destino.with_suffix(".parcial")
        shutil.copyfile(origem, parcial)
        parcial.replace(destino)
        log.info("banco_copiado_para_tmp", destino=str(destino))
    return destino


@lru_cache
def banco() -> Banco:
    return Banco(_caminho_gravavel())


def fechar_banco() -> None:
    if banco.cache_info().currsize:
        banco().close()
        banco.cache_clear()
