# db/

- `Dockerfile`: imagem `pgvector/pgvector:pg16` com `pg_cron` instalado.
- `migrations/`: SQL puro, aplicado em ordem por `python -m db.migrate`. O runner guarda nome e checksum em `public.schema_migrations` e avisa se um arquivo já aplicado for alterado.

| Migration | O que cria |
|---|---|
| `001` | Extensões (vector, pg_trgm, unaccent, pgcrypto), os schemas e a configuração de busca textual `pt_unaccent` |
| `002` | Schema `app`: filiais, modelos, frota, vendedores, clientes, contratos, leads, treinamentos |
| `003` | Schema `knowledge`: documentos e chunks, com índice HNSW no embedding e GIN no tsvector |
| `004` | Schema `agent`: conversas, mensagens, cache semântico, leads, handoffs (fila) e avaliações |
| `005` | Permissões do papel `agent_runtime` |
| `006` | Job do pg_cron que apaga cache expirado a cada 30 minutos (pulado se a extensão não existir) |

O papel `agent_runtime` é criado pelo `migrate.py`, com a senha de `AGENT_DB_PASSWORD`, antes de rodar os arquivos.

O projeto ainda não foi publicado, então as migrations foram editadas direto. Depois da primeira release, toda mudança vira um arquivo novo.
