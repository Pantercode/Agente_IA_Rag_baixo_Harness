CREATE SCHEMA IF NOT EXISTS app;                -- dados operacionais (frota, CRM, contratos)
CREATE SCHEMA IF NOT EXISTS analytics_staging;  -- dbt: staging (não usado pelo agente)
CREATE SCHEMA IF NOT EXISTS analytics;          -- dbt: marts (o que o agente lê)
CREATE SCHEMA IF NOT EXISTS knowledge;          -- RAG
CREATE SCHEMA IF NOT EXISTS agent;              -- memória, cache, leads e handoffs
