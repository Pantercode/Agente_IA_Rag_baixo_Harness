-- Base de conhecimento do RAG.

CREATE TABLE IF NOT EXISTS knowledge.documentos (
    id               bigserial PRIMARY KEY,
    fonte            text UNIQUE NOT NULL,          -- caminho do arquivo ou "modelo:SKU"
    titulo           text NOT NULL,
    tipo             text NOT NULL,                 -- politica, faq, guia_tecnico, ficha_tecnica, treinamento
    conteudo         text NOT NULL,
    conteudo_hash    text NOT NULL,
    indexado_hash    text,                          -- "<hash do conteúdo>|<provedor:modelo:dim do embedding>"
    metadados        jsonb NOT NULL DEFAULT '{}',
    atualizado_em    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS knowledge.chunks (
    id             bigserial PRIMARY KEY,
    documento_id   bigint NOT NULL REFERENCES knowledge.documentos(id) ON DELETE CASCADE,
    ordem          integer NOT NULL,
    texto          text NOT NULL,
    embedding      vector(768) NOT NULL,
    tsv            tsvector GENERATED ALWAYS AS (to_tsvector('public.pt_unaccent'::regconfig, texto)) STORED,
    metadados      jsonb NOT NULL DEFAULT '{}',
    criado_em      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (documento_id, ordem)
);

CREATE INDEX IF NOT EXISTS chunks_embedding_hnsw ON knowledge.chunks
    USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);
CREATE INDEX IF NOT EXISTS chunks_tsv_gin ON knowledge.chunks USING gin (tsv);
CREATE INDEX IF NOT EXISTS chunks_metadados_gin ON knowledge.chunks USING gin (metadados jsonb_path_ops);
