-- Schema operacional: catálogo técnico, frota de locação, estoque de venda, CRM e contratos.
-- Sem chaves estrangeiras: no DuckDB elas bloqueiam UPDATE na tabela pai. Os testes do dbt
-- conferem a integridade.

CREATE TABLE app.filiais (
    id              INTEGER PRIMARY KEY,
    codigo          VARCHAR UNIQUE NOT NULL,
    nome            VARCHAR NOT NULL,
    cidade          VARCHAR NOT NULL,
    uf              VARCHAR NOT NULL,
    regiao          VARCHAR NOT NULL CHECK (regiao IN ('sudeste','sul','centro-oeste','nordeste','norte')),
    telefone        VARCHAR,
    email           VARCHAR,
    ufs_atendidas   VARCHAR[] NOT NULL
);

CREATE TABLE app.modelos (
    id                    INTEGER PRIMARY KEY,
    sku                   VARCHAR UNIQUE NOT NULL,
    nome                  VARCHAR NOT NULL,
    categoria             VARCHAR NOT NULL CHECK (categoria IN (
                              'tesoura','lanca_articulada','lanca_telescopica',
                              'manipulador_telescopico','mastro_vertical','torre_iluminacao')),
    energia               VARCHAR NOT NULL CHECK (energia IN ('eletrica','diesel','hibrida','solar')),
    altura_trabalho_m     DOUBLE NOT NULL CHECK (altura_trabalho_m >= 0),
    altura_plataforma_m   DOUBLE NOT NULL CHECK (altura_plataforma_m >= 0),
    alcance_horizontal_m  DOUBLE NOT NULL DEFAULT 0,
    capacidade_kg         INTEGER NOT NULL CHECK (capacidade_kg > 0),
    largura_m             DOUBLE NOT NULL,
    comprimento_m         DOUBLE NOT NULL,
    peso_kg               INTEGER NOT NULL,
    uso                   VARCHAR NOT NULL CHECK (uso IN ('interno','externo','misto')),
    terreno               VARCHAR NOT NULL CHECK (terreno IN ('plano','irregular')),
    nao_marca_piso        BOOLEAN NOT NULL DEFAULT false,
    tracao_4x4            BOOLEAN NOT NULL DEFAULT false,
    diaria                DECIMAL(10,2) NOT NULL CHECK (diaria > 0),
    semanal               DECIMAL(10,2) NOT NULL CHECK (semanal > 0),
    mensal                DECIMAL(10,2) NOT NULL CHECK (mensal > 0),
    preco_novo            DECIMAL(12,2) NOT NULL CHECK (preco_novo > 0),  -- venda de máquina nova
    descricao             VARCHAR NOT NULL,
    aplicacoes            VARCHAR[] NOT NULL,
    imagem_url            VARCHAR,   -- foto real do produto; vazio = ilustração da categoria no front
    ativo                 BOOLEAN NOT NULL DEFAULT true
);

-- Unidades da frota: locação e, com status 'a_venda', seminovos.
CREATE TABLE app.frota (
    id             INTEGER PRIMARY KEY,
    numero_serie   VARCHAR UNIQUE NOT NULL,
    modelo_id      INTEGER NOT NULL,
    filial_id      INTEGER NOT NULL,
    ano            SMALLINT NOT NULL,
    horimetro      INTEGER NOT NULL DEFAULT 0,
    status         VARCHAR NOT NULL CHECK (status IN ('disponivel','locado','manutencao','reservado','a_venda')),
    preco_venda    DECIMAL(12,2),
    CHECK (status <> 'a_venda' OR preco_venda > 0)
);

-- Máquinas novas a pronta entrega. Sem linha ou com zero = sob encomenda.
CREATE TABLE app.estoque_novos (
    modelo_id      INTEGER NOT NULL,
    filial_id      INTEGER NOT NULL,
    quantidade     INTEGER NOT NULL CHECK (quantidade >= 0),
    PRIMARY KEY (modelo_id, filial_id)
);

CREATE TABLE app.vendedores (
    id                  INTEGER PRIMARY KEY,
    nome                VARCHAR NOT NULL,
    email               VARCHAR UNIQUE NOT NULL,
    telefone            VARCHAR,
    filial_id           INTEGER NOT NULL,
    ufs                 VARCHAR[] NOT NULL,
    segmentos           VARCHAR[] NOT NULL,
    especialidades      VARCHAR[] NOT NULL,   -- categorias de equipamento
    nivel               VARCHAR NOT NULL CHECK (nivel IN ('junior','pleno','senior','key_account')),
    capacidade_dia      SMALLINT NOT NULL DEFAULT 8,
    meta_mensal         DECIMAL(12,2) NOT NULL,
    ativo               BOOLEAN NOT NULL DEFAULT true
);

CREATE TABLE app.clientes (
    id              INTEGER PRIMARY KEY,
    razao_social    VARCHAR NOT NULL,
    cnpj            VARCHAR UNIQUE NOT NULL,
    segmento        VARCHAR NOT NULL,
    porte           VARCHAR NOT NULL CHECK (porte IN ('pequeno','medio','grande')),
    cidade          VARCHAR NOT NULL,
    uf              VARCHAR NOT NULL,
    contato_nome    VARCHAR,
    contato_email   VARCHAR,
    vendedor_id     INTEGER,   -- carteira
    criado_em       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE app.contratos (
    id            INTEGER PRIMARY KEY,
    cliente_id    INTEGER NOT NULL,
    vendedor_id   INTEGER NOT NULL,
    filial_id     INTEGER NOT NULL,
    tipo          VARCHAR NOT NULL CHECK (tipo IN ('locacao','venda_nova','venda_seminovo','treinamento')),
    status        VARCHAR NOT NULL CHECK (status IN ('proposta','ativo','encerrado','cancelado','perdido')),
    inicio        DATE NOT NULL,
    fim           DATE NOT NULL,
    valor_total   DECIMAL(12,2) NOT NULL CHECK (valor_total >= 0),
    criado_em     TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (fim >= inicio)
);

CREATE TABLE app.itens_contrato (
    id              INTEGER PRIMARY KEY,
    contrato_id     INTEGER NOT NULL,
    modelo_id       INTEGER,
    frota_id        INTEGER,
    descricao       VARCHAR,
    quantidade      INTEGER NOT NULL CHECK (quantidade > 0),
    periodo         VARCHAR NOT NULL CHECK (periodo IN ('diaria','semanal','mensal','unico')),
    valor_unitario  DECIMAL(12,2) NOT NULL CHECK (valor_unitario >= 0)
);

-- Histórico do CRM (leads anteriores ao agente).
CREATE TABLE app.leads (
    id             INTEGER PRIMARY KEY,
    cliente_id     INTEGER,
    vendedor_id    INTEGER,
    origem         VARCHAR NOT NULL CHECK (origem IN ('site','telefone','indicacao','evento','agente')),
    segmento       VARCHAR,
    uf             VARCHAR,
    categoria      VARCHAR,
    valor_estimado DECIMAL(12,2),
    status         VARCHAR NOT NULL CHECK (status IN ('novo','qualificado','encaminhado','em_negociacao','ganho','perdido')),
    criado_em      TIMESTAMPTZ NOT NULL,
    primeiro_contato_em TIMESTAMPTZ,
    fechado_em     TIMESTAMPTZ
);

CREATE TABLE app.treinamentos (
    id              INTEGER PRIMARY KEY,
    codigo          VARCHAR UNIQUE NOT NULL,
    nome            VARCHAR NOT NULL,
    carga_horaria_h SMALLINT NOT NULL,
    validade_meses  SMALLINT,
    preco_por_aluno DECIMAL(10,2) NOT NULL,
    pre_requisito   VARCHAR,
    descricao       VARCHAR NOT NULL
);
