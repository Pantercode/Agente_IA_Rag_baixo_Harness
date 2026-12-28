-- Base de conhecimento do RAG.
CREATE SEQUENCE knowledge.documentos_id;
CREATE SEQUENCE knowledge.chunks_id;

CREATE TABLE knowledge.documentos (
    id               BIGINT PRIMARY KEY DEFAULT nextval('knowledge.documentos_id'),
    fonte            VARCHAR UNIQUE NOT NULL,   -- caminho do arquivo ou "modelo:SKU"
    titulo           VARCHAR NOT NULL,
    tipo             VARCHAR NOT NULL,          -- politica, faq, guia_tecnico, ficha_tecnica, treinamento
    conteudo         VARCHAR NOT NULL,
    conteudo_hash    VARCHAR NOT NULL,
    indexado_hash    VARCHAR,                   -- "<hash do conteúdo>|<assinatura do embedding>"
    metadados        JSON NOT NULL DEFAULT '{}',
    atualizado_em    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Busca exata: com algumas centenas de chunks ela leva poucos milissegundos e dispensa índice HNSW.
CREATE TABLE knowledge.chunks (
    id             BIGINT PRIMARY KEY DEFAULT nextval('knowledge.chunks_id'),
    documento_id   BIGINT NOT NULL,
    ordem          INTEGER NOT NULL,
    texto          VARCHAR NOT NULL,
    embedding      FLOAT[768] NOT NULL,
    termos         VARCHAR[] NOT NULL,          -- radicais sem acento, com repetição (BM25)
    metadados      JSON NOT NULL DEFAULT '{}'
);
