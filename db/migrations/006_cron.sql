-- Expiração do cache semântico via pg_cron, quando a extensão existe e o usuário pode usá-la.
-- Sem pg_cron (CI, Render, Postgres gerenciado em geral) a consulta ao cache já filtra
-- expira_em > now(); esta migration só registra um aviso e segue.

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'pg_cron') THEN
        BEGIN
            CREATE EXTENSION IF NOT EXISTS pg_cron;
            PERFORM cron.schedule(
                'expirar-cache-semantico',
                '*/30 * * * *',
                $cmd$DELETE FROM agent.cache_semantico WHERE expira_em < now()$cmd$
            );
        EXCEPTION WHEN others THEN
            RAISE NOTICE 'pg_cron indisponível para este usuário/banco (%): expiração fica a cargo do filtro', SQLERRM;
        END;
    ELSE
        RAISE NOTICE 'pg_cron não instalado: expiração fica a cargo do filtro expira_em';
    END IF;
END $$;
