-- Memória de conversa, cache semântico, leads do agente e handoffs para vendedores.
CREATE SEQUENCE agent.mensagens_id;
CREATE SEQUENCE agent.cache_id;

CREATE TABLE agent.conversas (
    id                       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    papel                    VARCHAR NOT NULL CHECK (papel IN ('visitante','cliente','vendedor','gestor')),
    usuario_id               INTEGER,             -- cliente_id ou vendedor_id, vindo da sessão
    resumo                   VARCHAR,
    resumo_ate_mensagem_id   BIGINT,
    criado_em                TIMESTAMPTZ NOT NULL DEFAULT now(),
    atualizado_em            TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE agent.mensagens (
    id               BIGINT PRIMARY KEY DEFAULT nextval('agent.mensagens_id'),
    conversa_id      UUID NOT NULL,
    papel            VARCHAR NOT NULL CHECK (papel IN ('user','assistant')),
    conteudo         VARCHAR NOT NULL,
    intencao         VARCHAR,
    cache_hit        BOOLEAN NOT NULL DEFAULT false,
    fontes           JSON NOT NULL DEFAULT '[]',
    ferramentas      JSON NOT NULL DEFAULT '[]',
    passos           SMALLINT,
    latencia_ms      INTEGER,
    tokens_entrada   INTEGER,
    tokens_saida     INTEGER,
    trace_id         VARCHAR,
    criado_em        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE agent.cache_semantico (
    id                  BIGINT PRIMARY KEY DEFAULT nextval('agent.cache_id'),
    pergunta            VARCHAR NOT NULL,
    pergunta_embedding  FLOAT[768] NOT NULL,
    resposta            VARCHAR NOT NULL,
    fontes              JSON NOT NULL DEFAULT '[]',
    categoria           VARCHAR NOT NULL,
    hits                INTEGER NOT NULL DEFAULT 0,
    criado_em           TIMESTAMPTZ NOT NULL DEFAULT now(),
    ultimo_hit_em       TIMESTAMPTZ,
    expira_em           TIMESTAMPTZ NOT NULL
);

-- Lead qualificado pelo agente (uma linha por conversa; atualizado ao longo dela).
CREATE TABLE agent.leads (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversa_id       UUID UNIQUE NOT NULL,
    cliente_id        INTEGER,
    modalidade        VARCHAR NOT NULL DEFAULT 'locacao' CHECK (modalidade IN ('locacao','compra')),
    nome_contato      VARCHAR,
    empresa           VARCHAR,
    email             VARCHAR,
    telefone          VARCHAR,
    uf                VARCHAR,
    cidade            VARCHAR,
    segmento          VARCHAR,
    necessidade       JSON NOT NULL DEFAULT '{}',
    modelo_sugerido   VARCHAR,
    categoria         VARCHAR,
    valor_estimado    DECIMAL(12,2),
    score             SMALLINT CHECK (score BETWEEN 0 AND 100),
    temperatura       VARCHAR CHECK (temperatura IN ('frio','morno','quente')),
    status            VARCHAR NOT NULL DEFAULT 'novo'
                      CHECK (status IN ('novo','qualificado','encaminhado','em_negociacao','ganho','perdido')),
    criado_em         TIMESTAMPTZ NOT NULL DEFAULT now(),
    atualizado_em     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Passagem de bastão para um vendedor humano (com fila).
-- Ciclo: na_fila -> aberto (atribuído) -> aceito (vendedor assumiu) -> concluido (ganho/perdido).
CREATE TABLE agent.handoffs (
    id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lead_id            UUID NOT NULL,
    vendedor_id        INTEGER,                -- NULL enquanto está na fila
    requisitos         JSON NOT NULL DEFAULT '{}',  -- uf, segmento, categoria, valor: usados no despacho
    motivo_roteamento  JSON NOT NULL,          -- critérios e pontuação de cada candidato
    briefing           VARCHAR NOT NULL,       -- resumo para o vendedor
    prioridade         VARCHAR NOT NULL CHECK (prioridade IN ('baixa','media','alta','urgente')),
    sla_primeiro_contato TIMESTAMPTZ NOT NULL,
    status             VARCHAR NOT NULL DEFAULT 'aberto'
                       CHECK (status IN ('na_fila','aberto','aceito','concluido','recusado')),
    resultado          VARCHAR CHECK (resultado IN ('ganho','perdido')),
    criado_em          TIMESTAMPTZ NOT NULL DEFAULT now(),
    atribuido_em       TIMESTAMPTZ,
    aceito_em          TIMESTAMPTZ,
    concluido_em       TIMESTAMPTZ,
    CHECK (status = 'na_fila' OR vendedor_id IS NOT NULL),
    CHECK (status <> 'concluido' OR resultado IS NOT NULL)
);

-- Resultados das avaliações offline (evals) exibidos no painel de qualidade.
CREATE TABLE agent.avaliacoes (
    execucao_id   VARCHAR NOT NULL,
    suite         VARCHAR NOT NULL,
    metrica       VARCHAR NOT NULL,
    valor         DOUBLE NOT NULL,
    amostras      INTEGER NOT NULL,
    detalhes      JSON NOT NULL DEFAULT '{}',
    criado_em     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE agent.feedback (
    mensagem_id   BIGINT NOT NULL,
    nota          SMALLINT NOT NULL CHECK (nota IN (-1, 1)),
    comentario    VARCHAR,
    criado_em     TIMESTAMPTZ NOT NULL DEFAULT now()
);
