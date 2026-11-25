-- Memória de conversa, cache semântico, leads do agente e handoffs para vendedores.

CREATE TABLE IF NOT EXISTS agent.conversas (
    id                       uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    papel                    text NOT NULL CHECK (papel IN ('visitante','cliente','vendedor','gestor')),
    usuario_id               integer,             -- cliente_id ou vendedor_id, vindo da sessão
    resumo                   text,
    resumo_ate_mensagem_id   bigint,
    criado_em                timestamptz NOT NULL DEFAULT now(),
    atualizado_em            timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS agent.mensagens (
    id               bigserial PRIMARY KEY,
    conversa_id      uuid NOT NULL REFERENCES agent.conversas(id) ON DELETE CASCADE,
    papel            text NOT NULL CHECK (papel IN ('user','assistant')),
    conteudo         text NOT NULL,
    intencao         text,
    cache_hit        boolean NOT NULL DEFAULT false,
    fontes           jsonb NOT NULL DEFAULT '[]',
    ferramentas      jsonb NOT NULL DEFAULT '[]',
    passos           smallint,
    latencia_ms      integer,
    tokens_entrada   integer,
    tokens_saida     integer,
    trace_id         text,
    criado_em        timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS mensagens_conversa ON agent.mensagens (conversa_id, id);

CREATE TABLE IF NOT EXISTS agent.cache_semantico (
    id                  bigserial PRIMARY KEY,
    pergunta            text NOT NULL,
    pergunta_embedding  vector(768) NOT NULL,
    resposta            text NOT NULL,
    fontes              jsonb NOT NULL DEFAULT '[]',
    categoria           text NOT NULL,
    hits                integer NOT NULL DEFAULT 0,
    criado_em           timestamptz NOT NULL DEFAULT now(),
    ultimo_hit_em       timestamptz,
    expira_em           timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS cache_embedding_hnsw ON agent.cache_semantico
    USING hnsw (pergunta_embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS cache_expira ON agent.cache_semantico (expira_em);

-- Lead qualificado pelo agente (uma linha por conversa; atualizado ao longo dela).
CREATE TABLE IF NOT EXISTS agent.leads (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    conversa_id       uuid UNIQUE NOT NULL REFERENCES agent.conversas(id) ON DELETE CASCADE,
    cliente_id        integer,
    nome_contato      text,
    empresa           text,
    email             text,
    telefone          text,
    uf                char(2),
    cidade            text,
    segmento          text,
    necessidade       jsonb NOT NULL DEFAULT '{}',
    modelo_sugerido   text,
    categoria         text,
    valor_estimado    numeric(12,2),
    score             smallint CHECK (score BETWEEN 0 AND 100),
    temperatura       text CHECK (temperatura IN ('frio','morno','quente')),
    status            text NOT NULL DEFAULT 'novo'
                      CHECK (status IN ('novo','qualificado','encaminhado','em_negociacao','ganho','perdido')),
    criado_em         timestamptz NOT NULL DEFAULT now(),
    atualizado_em     timestamptz NOT NULL DEFAULT now()
);

-- Passagem de bastão para um vendedor humano (com fila).
-- Ciclo: na_fila -> aberto (atribuído) -> aceito (vendedor assumiu) -> concluido (ganho/perdido).
-- Cada vendedor tem um limite de atendimentos simultâneos; ao concluir, ele puxa o próximo da fila.
CREATE TABLE IF NOT EXISTS agent.handoffs (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    lead_id            uuid NOT NULL REFERENCES agent.leads(id) ON DELETE CASCADE,
    vendedor_id        integer,                -- NULL enquanto está na fila
    requisitos         jsonb NOT NULL DEFAULT '{}',  -- uf, segmento, categoria, valor: usados no despacho
    motivo_roteamento  jsonb NOT NULL,         -- critérios e pontuação de cada candidato
    briefing           text NOT NULL,          -- resumo para o vendedor
    prioridade         text NOT NULL CHECK (prioridade IN ('baixa','media','alta','urgente')),
    sla_primeiro_contato timestamptz NOT NULL,
    status             text NOT NULL DEFAULT 'aberto'
                       CHECK (status IN ('na_fila','aberto','aceito','concluido','recusado')),
    resultado          text CHECK (resultado IN ('ganho','perdido')),
    criado_em          timestamptz NOT NULL DEFAULT now(),
    atribuido_em       timestamptz,
    aceito_em          timestamptz,
    concluido_em       timestamptz,
    CHECK (status = 'na_fila' OR vendedor_id IS NOT NULL),
    CHECK (status <> 'concluido' OR resultado IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS handoffs_vendedor ON agent.handoffs (vendedor_id, status, criado_em);
CREATE INDEX IF NOT EXISTS handoffs_fila ON agent.handoffs (criado_em) WHERE status = 'na_fila';

-- Resultados das avaliações offline (evals) exibidos no painel de qualidade.
CREATE TABLE IF NOT EXISTS agent.avaliacoes (
    id            bigserial PRIMARY KEY,
    execucao_id   text NOT NULL,
    suite         text NOT NULL,
    metrica       text NOT NULL,
    valor         double precision NOT NULL,
    amostras      integer NOT NULL,
    detalhes      jsonb NOT NULL DEFAULT '{}',
    criado_em     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS avaliacoes_suite ON agent.avaliacoes (suite, metrica, criado_em DESC);

CREATE TABLE IF NOT EXISTS agent.feedback (
    id            bigserial PRIMARY KEY,
    mensagem_id   bigint NOT NULL REFERENCES agent.mensagens(id) ON DELETE CASCADE,
    nota          smallint NOT NULL CHECK (nota IN (-1, 1)),
    comentario    text,
    criado_em     timestamptz NOT NULL DEFAULT now()
);
