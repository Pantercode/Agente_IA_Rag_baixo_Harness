"""Ingestão incremental da base de conhecimento.

1. Coleta documentos: markdown em knowledge/docs + fichas técnicas geradas do catálogo.
2. Upsert em knowledge.documentos (hash do conteúdo).
3. Reindexa (chunk + embedding) só os documentos cujo hash mudou.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from core.config import settings
from core.db import Banco, Conexao
from core.llm import Embedder, get_embedder
from core.logging import get_logger
from core.text import radicais
from domain import produto
from ingestion.chunking import chunk_document, parse_front_matter

log = get_logger(__name__)
DOCS_DIR = Path(__file__).resolve().parent.parent / "knowledge" / "docs"

CATEGORIA_LABEL = {
    "tesoura": "Plataforma tesoura",
    "lanca_articulada": "Lança articulada",
    "lanca_telescopica": "Lança telescópica",
    "manipulador_telescopico": "Manipulador telescópico",
    "mastro_vertical": "Mastro vertical",
    "torre_iluminacao": "Torre de iluminação",
}


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def coletar_markdown() -> list[dict]:
    docs = []
    for path in sorted(DOCS_DIR.glob("*.md")):
        meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
        docs.append({
            "fonte": f"docs/{path.name}",
            "titulo": meta.get("titulo", path.stem),
            "tipo": meta.get("tipo", "geral"),
            "conteudo": body,
            "metadados": {"arquivo": path.name},
        })
    return docs


def ficha_tecnica(m: dict) -> str:
    def num(v: object) -> str:
        return f"{float(v):.1f}".replace(".", ",")

    linhas = [
        f"# {m['nome']} ({m['sku']})",
        "",
        f"## Visão geral\n{m['descricao']}",
        f"Categoria: {CATEGORIA_LABEL.get(m['categoria'], m['categoria'])}. Energia: {m['energia']}. "
        f"Uso: {m['uso']}. Terreno: {m['terreno']}.",
        "",
        "## Especificações",
        f"- Altura de trabalho: {num(m['altura_trabalho_m'])} m",
        f"- Altura da plataforma: {num(m['altura_plataforma_m'])} m",
        f"- Alcance horizontal: {num(m['alcance_horizontal_m'])} m",
        f"- Capacidade: {m['capacidade_kg']} kg",
        f"- Dimensões (L x C): {num(m['largura_m'])} m x {num(m['comprimento_m'])} m",
        f"- Peso: {m['peso_kg']} kg",
        f"- Pneus não marcantes: {'sim' if m['nao_marca_piso'] else 'não'}",
        f"- Tração 4x4: {'sim' if m['tracao_4x4'] else 'não'}",
        "",
        "## Aplicações típicas",
        ", ".join(m["aplicacoes"]) + ".",
        "",
        "## Perguntas comuns sobre este modelo",
        *[f"- {k.replace('_', ' ').capitalize()}: {v}" for k, v in produto.fatos(m).items()],
        "",
        "## Tarifas de tabela",
        f"Diária R$ {m['diaria']:.2f}, semanal R$ {m['semanal']:.2f}, mensal R$ {m['mensal']:.2f}. "
        "Frete e impostos à parte; valores confirmados pelo consultor.",
        "",
        "## Preço de compra",
        f"Nova: R$ {m['preco_novo']:.2f}. Também pode haver unidades seminovas à venda. "
        "Frete e impostos à parte; valores confirmados pelo consultor.",
    ]
    return "\n".join(linhas)


def coletar_fichas(conn: Conexao) -> list[dict]:
    rows = conn.execute("SELECT * FROM app.modelos WHERE ativo ORDER BY sku").fetchall()
    return [
        {
            "fonte": f"modelo:{m['sku']}",
            "titulo": f"Ficha técnica {m['sku']}",
            "tipo": "ficha_tecnica",
            "conteudo": ficha_tecnica(m),
            "metadados": {"sku": m["sku"], "categoria": m["categoria"]},
        }
        for m in rows
    ]


def upsert_documentos(conn: Conexao, docs: list[dict]) -> None:
    fontes = [d["fonte"] for d in docs]
    for d in docs:
        conn.execute(
            """INSERT INTO knowledge.documentos (fonte, titulo, tipo, conteudo, conteudo_hash, metadados)
               VALUES ($fonte, $titulo, $tipo, $conteudo, $hash, $meta)
               ON CONFLICT (fonte) DO UPDATE SET
                 titulo = EXCLUDED.titulo, tipo = EXCLUDED.tipo, conteudo = EXCLUDED.conteudo,
                 conteudo_hash = EXCLUDED.conteudo_hash, metadados = EXCLUDED.metadados,
                 atualizado_em = now()
               WHERE knowledge.documentos.conteudo_hash IS DISTINCT FROM EXCLUDED.conteudo_hash""",
            {**d, "hash": _hash(d["titulo"] + d["conteudo"]), "meta": json.dumps(d["metadados"])},
        )
    # Documentos removidos da origem saem do índice.
    conn.execute("DELETE FROM knowledge.chunks WHERE documento_id IN "
                 "(SELECT id FROM knowledge.documentos WHERE NOT (fonte = ANY(?::VARCHAR[])))", (fontes,))
    conn.execute("DELETE FROM knowledge.documentos WHERE NOT (fonte = ANY(?::VARCHAR[]))", (fontes,))


def assinatura_embedding() -> str:
    """Muda quando o provedor/modelo/dimensão de embedding muda -> força reindexação."""
    modelo = settings.embedding_model if settings.embeddings_provider == "gemini" else "hash"
    return f"{settings.embeddings_provider}:{modelo}:{settings.embedding_dim}"


def reindexar(db: Banco, embedder: Embedder) -> int:
    assinatura = assinatura_embedding()
    with db.connection(escrita=True) as conn:
        trocou_modelo = conn.execute(
            "SELECT 1 FROM knowledge.documentos WHERE indexado_hash IS NOT NULL "
            "AND split_part(indexado_hash, '|', 2) <> ? LIMIT 1",
            (assinatura,),
        ).fetchone()
        if trocou_modelo:
            # Vetores de modelos diferentes não são comparáveis: o cache semântico também é invalidado.
            conn.execute("DELETE FROM agent.cache_semantico")
            log.warning("modelo_de_embedding_mudou_reindexando_tudo", assinatura=assinatura)
        pendentes = conn.execute(
            """SELECT id, titulo, tipo, conteudo, conteudo_hash, metadados FROM knowledge.documentos
               WHERE indexado_hash IS DISTINCT FROM conteudo_hash || '|' || ?""",
            (assinatura,),
        ).fetchall()
    total = 0
    for doc in pendentes:
        chunks = chunk_document(doc["titulo"], doc["conteudo"])
        vecs = embedder.embed([c.texto for c in chunks], task="RETRIEVAL_DOCUMENT")
        with db.connection(escrita=True) as conn:
            conn.execute("DELETE FROM knowledge.chunks WHERE documento_id = ?", (doc["id"],))
            conn.inserir(
                """INSERT INTO knowledge.chunks (documento_id, ordem, texto, embedding, termos, metadados)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                [
                    (doc["id"], c.ordem, c.texto, list(v), radicais(c.texto),
                     json.dumps({**doc["metadados"], "tipo": doc["tipo"], "secao": c.secao}))
                    for c, v in zip(chunks, vecs, strict=True)
                ],
            )
            conn.execute(
                "UPDATE knowledge.documentos SET indexado_hash = conteudo_hash || '|' || ? WHERE id = ?",
                (assinatura, doc["id"]),
            )
        total += len(chunks)
        log.info("documento_indexado", titulo=doc["titulo"], chunks=len(chunks))
    return total


def indexar(db: Banco, embedder: Embedder | None = None) -> int:
    embedder = embedder or get_embedder()
    with db.connection(escrita=True) as conn:
        docs = coletar_markdown() + coletar_fichas(conn)
        upsert_documentos(conn, docs)
    n = reindexar(db, embedder)
    log.info("indexacao_ok", documentos=len(docs), chunks_novos=n)
    return n
