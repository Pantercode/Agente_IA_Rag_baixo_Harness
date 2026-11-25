-- Expiração do cache semântico via pg_cron (quando a extensão estiver disponível).
-- Em ambientes sem pg_cron (ex.: CI) a consulta ao cache já filtra expira_em > now().

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'pg_cron') THEN
        CREATE EXTENSION IF NOT EXISTS pg_cron;
        PERFORM cron.schedule(
            'expirar-cache-semantico',
            '*/30 * * * *',
            $cmd$DELETE FROM agent.cache_semantico WHERE expira_em < now()$cmd$
        );
    ELSE
        RAISE NOTICE 'pg_cron indisponível: expiração fica a cargo do filtro expira_em';
    END IF;
END $$;
