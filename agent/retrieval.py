"""Busca híbrida: vetorial (cosseno no DuckDB) + termos (BM25), fundidas por RRF,
com reranking opcional por cross-encoder open source."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache

from core.config import settings
from core.db import Banco
from core.llm import Embedder
from core.logging import get_logger
from core.text import bm25, radicais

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
    def __init__(self, db: Banco, embedder: Embedder) -> None:
        self.db = db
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
        with self.db.connection() as conn:
            linhas = conn.execute(
                """SELECT c.id, c.termos, array_cosine_distance(c.embedding, $emb::FLOAT[768]) AS dist
                   FROM knowledge.chunks c JOIN knowledge.documentos d ON d.id = c.documento_id
                   WHERE $tipos::VARCHAR[] IS NULL OR d.tipo = ANY($tipos::VARCHAR[])
                   ORDER BY dist, c.id""",
                {"emb": emb, "tipos": tipos},
            ).fetchall()
            vec_ids = [r["id"] for r in linhas[:n]]
            fts_ids = bm25(radicais(query), {r["id"]: r["termos"] for r in linhas})[:n]
            fused = rrf_fuse([vec_ids, fts_ids], k=settings.rrf_k)[:n]
            if not fused:
                return []
            ids = [i for i, _ in fused]
            rows = {
                r["id"]: r
                for r in conn.execute(
                    """SELECT c.id, c.texto, d.titulo, d.fonte, d.tipo
                       FROM knowledge.chunks c JOIN knowledge.documentos d ON d.id = c.documento_id
                       WHERE c.id = ANY(?)""",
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
