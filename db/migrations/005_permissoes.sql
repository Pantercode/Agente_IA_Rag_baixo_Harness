-- Princípio do menor privilégio para o papel do agente (criado por db/migrate.py).
-- O agente NUNCA lê o schema app diretamente: só os marts testados pelo dbt.

REVOKE ALL ON SCHEMA app, analytics_staging FROM agent_runtime;

GRANT USAGE ON SCHEMA analytics, knowledge, agent TO agent_runtime;

GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO agent_runtime;
GRANT SELECT ON ALL TABLES IN SCHEMA knowledge TO agent_runtime;
-- Tabelas criadas depois (dbt) herdam o SELECT.
ALTER DEFAULT PRIVILEGES IN SCHEMA analytics GRANT SELECT ON TABLES TO agent_runtime;
ALTER DEFAULT PRIVILEGES IN SCHEMA knowledge GRANT SELECT ON TABLES TO agent_runtime;

GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA agent TO agent_runtime;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA agent TO agent_runtime;
