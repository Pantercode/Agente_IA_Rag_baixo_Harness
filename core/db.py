"""Pools de conexão Postgres (um por papel de banco)."""

from __future__ import annotations

from functools import lru_cache

import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from core.config import settings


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


@lru_cache
def owner_pool() -> ConnectionPool:
    """Pool do dono do banco: ingestão e rotas de escrita do app."""
    return _pool(settings.database_url, "owner")


@lru_cache
def agent_pool() -> ConnectionPool:
    """Pool do agente: SELECT em analytics/knowledge, escrita só no schema agent."""
    return _pool(settings.agent_database_url, "agent")


def close_pools() -> None:
    for fn in (owner_pool, agent_pool):
        if fn.cache_info().currsize:
            fn().close()
            fn.cache_clear()
