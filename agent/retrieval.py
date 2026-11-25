"""Busca híbrida: vetorial (pgvector/HNSW) + full-text (tsvector), fundidas por RRF,
com reranking opcional por cross-encoder open source."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from psycopg_pool import ConnectionPool

from core.config import settings
from core.llm import Embedder
from core.logging import get_logger
from core.text import to_tsquery_or

log = get_logger(__name__)


@dataclass
class Trecho:
    chunk_id: int
    texto: str
    titulo: str
    fonte: str
    tipo: str
    score: float


def rrf_fuse(rankings: Sequence[Sequence[int]], k: int = 60) -> list[tuple[int, float]]:
    """Reciprocal Rank Fusion: soma 1/(k + posição) de cada lista."""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for pos, doc_id in enumerate(ranking, start=1):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + pos)
    return sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))


@lru_cache
def _cross_encoder(model_name: str):  # pragma: no cover - depende de modelo baixado
    from sentence_transformers import CrossEncoder

    log.info("carregando_reranker", modelo=model_name)
    return CrossEncoder(model_name, max_length=512)


class HybridRetriever:
    def __init__(self, pool: ConnectionPool, embedder: Embedder) -> None:
        self.pool = pool
        self.embedder = embedder

    def search(
        self,
        query: str,
        *,
        tipos: list[str] | None = None,
        k: int | None = None,
        embedding: list[float] | None = None,
    ) -> list[Trecho]:
        k = k or settings.retrieval_top_k
        n = settings.retrieval_candidates
        emb = embedding or self.embedder.embed([query], task="RETRIEVAL_QUERY")[0]
        tsq = to_tsquery_or(query)
        params = {"emb": np.asarray(emb, dtype=np.float32), "tipos": tipos, "n": n, "tsq": tsq}
        filtro = "(%(tipos)s::text[] IS NULL OR d.tipo = ANY(%(tipos)s::text[]))"
        with self.pool.connection() as conn:
            vec_ids = [
                r["id"]
                for r in conn.execute(
                    f"""SELECT c.id FROM knowledge.chunks c JOIN knowledge.documentos d ON d.id = c.documento_id
                        WHERE {filtro} ORDER BY c.embedding <=> %(emb)s LIMIT %(n)s""",
                    params,
                )
            ]
            fts_ids = []
            if tsq:
                fts_ids = [
                    r["id"]
                    for r in conn.execute(
                        f"""SELECT c.id FROM knowledge.chunks c JOIN knowledge.documentos d ON d.id = c.documento_id,
                                   to_tsquery('public.pt_unaccent', %(tsq)s) q
                            WHERE c.tsv @@ q AND {filtro}
                            ORDER BY ts_rank_cd(c.tsv, q) DESC LIMIT %(n)s""",
                        params,
                    )
                ]
            fused = rrf_fuse([vec_ids, fts_ids], k=settings.rrf_k)[:n]
            if not fused:
                return []
            ids = [i for i, _ in fused]
            rows = {
                r["id"]: r
                for r in conn.execute(
                    """SELECT c.id, c.texto, d.titulo, d.fonte, d.tipo
                       FROM knowledge.chunks c JOIN knowledge.documentos d ON d.id = c.documento_id
                       WHERE c.id = ANY(%s)""",
                    (ids,),
                )
            }
        trechos = [
            Trecho(i, rows[i]["texto"], rows[i]["titulo"], rows[i]["fonte"], rows[i]["tipo"], s)
            for i, s in fused
            if i in rows
        ]
        if settings.reranker_model and len(trechos) > 1:
            ce = _cross_encoder(settings.reranker_model)
            scores = ce.predict([(query, t.texto) for t in trechos])
            for t, s in zip(trechos, scores, strict=True):
                t.score = float(s)
            trechos.sort(key=lambda t: -t.score)
        return trechos[:k]
