-- Extensões, schemas e configuração de busca textual em português sem acento.

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS unaccent;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE SCHEMA IF NOT EXISTS app;                -- dados operacionais (frota, CRM, contratos)
CREATE SCHEMA IF NOT EXISTS analytics_staging;  -- dbt: staging (não exposto ao agente)
CREATE SCHEMA IF NOT EXISTS analytics;          -- dbt: marts (único lido pelo agente)
CREATE SCHEMA IF NOT EXISTS knowledge;          -- RAG
CREATE SCHEMA IF NOT EXISTS agent;              -- memória, cache, leads e handoffs

-- unaccent não é IMMUTABLE; este wrapper permite usá-lo em índices e colunas geradas.
CREATE OR REPLACE FUNCTION public.f_unaccent(text)
RETURNS text LANGUAGE sql IMMUTABLE PARALLEL SAFE STRICT
AS $$ SELECT public.unaccent('public.unaccent'::regdictionary, $1) $$;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_ts_config WHERE cfgname = 'pt_unaccent') THEN
        CREATE TEXT SEARCH CONFIGURATION public.pt_unaccent (COPY = pg_catalog.portuguese);
        ALTER TEXT SEARCH CONFIGURATION public.pt_unaccent
            ALTER MAPPING FOR hword, hword_part, word WITH public.unaccent, portuguese_stem;
    END IF;
END $$;
