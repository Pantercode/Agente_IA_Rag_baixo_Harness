"""Cache semântico para perguntas estáticas (políticas, FAQ, especificações)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from core.config import settings
from core.db import Banco


@dataclass
class CacheHit:
    id: int
    resposta: str
    fontes: list[dict]
    similaridade: float


class SemanticCache:
    def __init__(self, db: Banco, threshold: float | None = None, ttl_hours: int | None = None):
        self.db = db
        self.threshold = threshold if threshold is not None else settings.cache_threshold
        self.ttl = timedelta(hours=ttl_hours if ttl_hours is not None else settings.cache_ttl_hours)

    def lookup(self, embedding: list[float], categoria: str) -> CacheHit | None:
        with self.db.connection(escrita=True) as conn:
            row = conn.execute(
                """SELECT id, resposta, fontes, 1 - array_cosine_distance(pergunta_embedding, $e::FLOAT[768]) AS sim
                   FROM agent.cache_semantico
                   WHERE categoria = $c AND expira_em > now()
                   ORDER BY sim DESC
                   LIMIT 1""",
                {"e": embedding, "c": categoria},
            ).fetchone()
            if not row or row["sim"] < self.threshold:
                return None
            conn.execute(
                "UPDATE agent.cache_semantico SET hits = hits + 1, ultimo_hit_em = now() WHERE id = ?",
                (row["id"],),
            )
        return CacheHit(row["id"], row["resposta"], row["fontes"] or [], float(row["sim"]))

    def store(self, pergunta: str, embedding: list[float], resposta: str, fontes: list[dict], categoria: str) -> bool:
        """Grava só se ainda não houver pergunta equivalente válida (evita duplicata entre
        requisições simultâneas). A trava de escrita serializa a checagem + inserção.
        Retorna True se gravou."""
        with self.db.connection(escrita=True) as conn:
            conn.execute("DELETE FROM agent.cache_semantico WHERE expira_em < now()")
            row = conn.execute(
                """INSERT INTO agent.cache_semantico
                       (pergunta, pergunta_embedding, resposta, fontes, categoria, expira_em)
                   SELECT $p, $e::FLOAT[768], $r, $f, $c, $x
                   WHERE NOT EXISTS (
                       SELECT 1 FROM agent.cache_semantico
                       WHERE categoria = $c AND expira_em > now()
                         AND 1 - array_cosine_distance(pergunta_embedding, $e::FLOAT[768]) >= $t)
                   RETURNING id""",
                {"p": pergunta, "e": embedding, "r": resposta, "f": json.dumps(fontes, ensure_ascii=False),
                 "c": categoria, "x": datetime.now(UTC) + self.ttl, "t": self.threshold},
            ).fetchone()
        return row is not None
