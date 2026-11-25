"""Pools de conexão Postgres (um por papel de banco)."""

from __future__ import annotations

from functools import lru_cache
from urllib.parse import quote, urlparse, urlunparse

import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from core.config import settings
from core.logging import get_logger

log = get_logger(__name__)


def _configure(conn: psycopg.Connection) -> None:
    register_vector(conn)


def _pool(dsn: str, name: str, max_size: int = 10) -> ConnectionPool:
    return ConnectionPool(
        dsn,
        name=name,
        min_size=1,
        max_size=max_size,
        kwargs={"row_factory": dict_row, "autocommit": False},
        configure=_configure,
        open=True,
    )


def dsn_agente() -> str:
    """DSN do papel restrito do agente.

    Ordem: AGENT_DATABASE_URL explícita -> derivada de DATABASE_URL com usuário agent_runtime
    -> DATABASE_URL (quando o provedor não permite criar papéis, ex.: alguns Postgres gerenciados).
    """
    if settings.agent_database_url:
        return settings.agent_database_url
    u = urlparse(settings.database_url)
    netloc = f"agent_runtime:{quote(settings.agent_db_password, safe='')}@{u.hostname}"
    if u.port:
        netloc += f":{u.port}"
    derivada = urlunparse(u._replace(netloc=netloc))
    try:
        psycopg.connect(derivada, connect_timeout=5).close()
        return derivada
    except psycopg.OperationalError:
        log.warning("papel_agent_runtime_indisponivel_usando_dono_do_banco")
        return settings.database_url


@lru_cache
def owner_pool() -> ConnectionPool:
    """Pool do dono do banco: ingestão e rotas de escrita do app."""
    return _pool(settings.database_url, "owner")


@lru_cache
def agent_pool() -> ConnectionPool:
    """Pool do agente: SELECT em analytics/knowledge, escrita só no schema agent."""
    return _pool(dsn_agente(), "agent")


def close_pools() -> None:
    for fn in (owner_pool, agent_pool):
        if fn.cache_info().currsize:
            fn().close()
            fn.cache_clear()
