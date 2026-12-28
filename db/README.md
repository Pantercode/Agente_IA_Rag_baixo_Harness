# db/

O banco é um arquivo DuckDB (`data/altivo.duckdb`, fora do git).

- `preparar.py`: gera tudo na ordem certa: migrations, dados sintéticos, `dbt build` e índice do RAG. `--recriar` começa do zero.
- `migrate.py`: aplica os SQL de `migrations/` em ordem e guarda nome e checksum em `main.schema_migrations`.

| Migration | O que cria |
|---|---|
| `001` | Os schemas |
| `002` | Schema `app`: filiais, modelos (com preço de aluguel e de venda), frota, estoque de novas, vendedores, clientes, contratos, leads, treinamentos |
| `003` | Schema `knowledge`: documentos e chunks, com o vetor e os radicais de cada trecho |
| `004` | Schema `agent`: conversas, mensagens, cache semântico, leads, handoffs (fila) e avaliações |

O DuckDB aceita um processo escritor por vez: pare a API antes de rodar estes comandos.
