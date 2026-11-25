"""Cache semântico para perguntas estáticas (políticas, FAQ, especificações)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import numpy as np
from psycopg_pool import ConnectionPool

from core.config import settings


@dataclass
class CacheHit:
    id: int
    resposta: str
    fontes: list[dict]
    similaridade: float


class SemanticCache:
    def __init__(self, pool: ConnectionPool, threshold: float | None = None, ttl_hours: int | None = None):
        self.pool = pool
        self.threshold = threshold if threshold is not None else settings.cache_threshold
        self.ttl = timedelta(hours=ttl_hours if ttl_hours is not None else settings.cache_ttl_hours)

    def lookup(self, embedding: list[float], categoria: str) -> CacheHit | None:
        emb = np.asarray(embedding, dtype=np.float32)
        with self.pool.connection() as conn:
            row = conn.execute(
                """SELECT id, resposta, fontes, 1 - (pergunta_embedding <=> %s) AS sim
                   FROM agent.cache_semantico
                   WHERE categoria = %s AND expira_em > now()
                   ORDER BY pergunta_embedding <=> %s
                   LIMIT 1""",
                (emb, categoria, emb),
            ).fetchone()
            if not row or row["sim"] < self.threshold:
                return None
            conn.execute(
                "UPDATE agent.cache_semantico SET hits = hits + 1, ultimo_hit_em = now() WHERE id = %s",
                (row["id"],),
            )
        return CacheHit(row["id"], row["resposta"], row["fontes"] or [], float(row["sim"]))

    def store(self, pergunta: str, embedding: list[float], resposta: str, fontes: list[dict], categoria: str) -> bool:
        """Grava só se ainda não houver pergunta equivalente válida (evita duplicata entre
        requisições simultâneas). O lock por categoria serializa a checagem + inserção.
        Retorna True se gravou."""
        emb = np.asarray(embedding, dtype=np.float32)
        with self.pool.connection() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtext('altivo:cache:' || %s))", (categoria,))
            row = conn.execute(
                """INSERT INTO agent.cache_semantico
                       (pergunta, pergunta_embedding, resposta, fontes, categoria, expira_em)
                   SELECT %(p)s, %(e)s, %(r)s, %(f)s, %(c)s, %(x)s
                   WHERE NOT EXISTS (
                       SELECT 1 FROM agent.cache_semantico
                       WHERE categoria = %(c)s AND expira_em > now()
                         AND 1 - (pergunta_embedding <=> %(e)s) >= %(t)s)
                   RETURNING id""",
                {"p": pergunta, "e": emb, "r": resposta, "f": json.dumps(fontes, ensure_ascii=False),
                 "c": categoria, "x": datetime.now(UTC) + self.ttl, "t": self.threshold},
            ).fetchone()
        return row is not None
