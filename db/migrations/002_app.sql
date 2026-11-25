-- Schema operacional: catálogo técnico, frota por filial, CRM e contratos.

CREATE TABLE IF NOT EXISTS app.filiais (
    id              serial PRIMARY KEY,
    codigo          text UNIQUE NOT NULL,
    nome            text NOT NULL,
    cidade          text NOT NULL,
    uf              char(2) NOT NULL,
    regiao          text NOT NULL CHECK (regiao IN ('sudeste','sul','centro-oeste','nordeste','norte')),
    telefone        text,
    email           text,
    ufs_atendidas   char(2)[] NOT NULL DEFAULT '{}',
    criado_em       timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app.modelos (
    id                    serial PRIMARY KEY,
    sku                   text UNIQUE NOT NULL,
    nome                  text NOT NULL,
    categoria             text NOT NULL CHECK (categoria IN (
                              'tesoura','lanca_articulada','lanca_telescopica',
                              'manipulador_telescopico','mastro_vertical','torre_iluminacao')),
    energia               text NOT NULL CHECK (energia IN ('eletrica','diesel','hibrida','solar')),
    altura_trabalho_m     numeric(5,2) NOT NULL CHECK (altura_trabalho_m >= 0),
    altura_plataforma_m   numeric(5,2) NOT NULL CHECK (altura_plataforma_m >= 0),
    alcance_horizontal_m  numeric(5,2) NOT NULL DEFAULT 0,
    capacidade_kg         integer NOT NULL CHECK (capacidade_kg > 0),
    largura_m             numeric(4,2) NOT NULL,
    comprimento_m         numeric(4,2) NOT NULL,
    peso_kg               integer NOT NULL,
    uso                   text NOT NULL CHECK (uso IN ('interno','externo','misto')),
    terreno               text NOT NULL CHECK (terreno IN ('plano','irregular')),
    nao_marca_piso        boolean NOT NULL DEFAULT false,
    tracao_4x4            boolean NOT NULL DEFAULT false,
    diaria                numeric(10,2) NOT NULL CHECK (diaria > 0),
    semanal               numeric(10,2) NOT NULL CHECK (semanal > 0),
    mensal                numeric(10,2) NOT NULL CHECK (mensal > 0),
    descricao             text NOT NULL,
    aplicacoes            text[] NOT NULL DEFAULT '{}',
    imagem_url            text,   -- foto real do produto; vazio = ilustração da categoria no front
    ativo                 boolean NOT NULL DEFAULT true
);
CREATE INDEX IF NOT EXISTS modelos_nome_trgm ON app.modelos
    USING gin (public.f_unaccent(lower(nome)) gin_trgm_ops);

CREATE TABLE IF NOT EXISTS app.frota (
    id             serial PRIMARY KEY,
    numero_serie   text UNIQUE NOT NULL,
    modelo_id      integer NOT NULL REFERENCES app.modelos(id),
    filial_id      integer NOT NULL REFERENCES app.filiais(id),
    ano            smallint NOT NULL,
    horimetro      integer NOT NULL DEFAULT 0,
    status         text NOT NULL CHECK (status IN ('disponivel','locado','manutencao','reservado','a_venda')),
    preco_venda    numeric(12,2),
    atualizado_em  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS frota_modelo_filial ON app.frota (modelo_id, filial_id, status);

CREATE TABLE IF NOT EXISTS app.vendedores (
    id                  serial PRIMARY KEY,
    nome                text NOT NULL,
    email               text UNIQUE NOT NULL,
    telefone            text,
    filial_id           integer NOT NULL REFERENCES app.filiais(id),
    ufs                 char(2)[] NOT NULL,
    segmentos           text[] NOT NULL DEFAULT '{}',
    especialidades      text[] NOT NULL DEFAULT '{}',   -- categorias de equipamento
    nivel               text NOT NULL CHECK (nivel IN ('junior','pleno','senior','key_account')),
    capacidade_dia      smallint NOT NULL DEFAULT 8,
    meta_mensal         numeric(12,2) NOT NULL,
    ativo               boolean NOT NULL DEFAULT true
);

CREATE TABLE IF NOT EXISTS app.clientes (
    id              serial PRIMARY KEY,
    razao_social    text NOT NULL,
    cnpj            text UNIQUE NOT NULL,
    segmento        text NOT NULL,
    porte           text NOT NULL CHECK (porte IN ('pequeno','medio','grande')),
    cidade          text NOT NULL,
    uf              char(2) NOT NULL,
    contato_nome    text,
    contato_email   text,
    vendedor_id     integer REFERENCES app.vendedores(id),   -- carteira
    criado_em       timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app.contratos (
    id            serial PRIMARY KEY,
    cliente_id    integer NOT NULL REFERENCES app.clientes(id),
    vendedor_id   integer NOT NULL REFERENCES app.vendedores(id),
    filial_id     integer NOT NULL REFERENCES app.filiais(id),
    tipo          text NOT NULL CHECK (tipo IN ('locacao','venda_seminovo','treinamento')),
    status        text NOT NULL CHECK (status IN ('proposta','ativo','encerrado','cancelado','perdido')),
    inicio        date NOT NULL,
    fim           date NOT NULL,
    valor_total   numeric(12,2) NOT NULL CHECK (valor_total >= 0),
    criado_em     timestamptz NOT NULL DEFAULT now(),
    CHECK (fim >= inicio)
);
CREATE INDEX IF NOT EXISTS contratos_cliente ON app.contratos (cliente_id);
CREATE INDEX IF NOT EXISTS contratos_vendedor_inicio ON app.contratos (vendedor_id, inicio);

CREATE TABLE IF NOT EXISTS app.itens_contrato (
    id              serial PRIMARY KEY,
    contrato_id     integer NOT NULL REFERENCES app.contratos(id) ON DELETE CASCADE,
    modelo_id       integer REFERENCES app.modelos(id),
    frota_id        integer REFERENCES app.frota(id),
    descricao       text,
    quantidade      integer NOT NULL CHECK (quantidade > 0),
    periodo         text NOT NULL CHECK (periodo IN ('diaria','semanal','mensal','unico')),
    valor_unitario  numeric(12,2) NOT NULL CHECK (valor_unitario >= 0)
);

-- Histórico do CRM (leads anteriores ao agente).
CREATE TABLE IF NOT EXISTS app.leads (
    id             serial PRIMARY KEY,
    cliente_id     integer REFERENCES app.clientes(id),
    vendedor_id    integer REFERENCES app.vendedores(id),
    origem         text NOT NULL CHECK (origem IN ('site','telefone','indicacao','evento','agente')),
    segmento       text,
    uf             char(2),
    categoria      text,
    valor_estimado numeric(12,2),
    status         text NOT NULL CHECK (status IN ('novo','qualificado','encaminhado','em_negociacao','ganho','perdido')),
    criado_em      timestamptz NOT NULL,
    primeiro_contato_em timestamptz,
    fechado_em     timestamptz
);

CREATE TABLE IF NOT EXISTS app.treinamentos (
    id              serial PRIMARY KEY,
    codigo          text UNIQUE NOT NULL,
    nome            text NOT NULL,
    carga_horaria_h smallint NOT NULL,
    validade_meses  smallint,
    preco_por_aluno numeric(10,2) NOT NULL,
    pre_requisito   text,
    descricao       text NOT NULL
);
