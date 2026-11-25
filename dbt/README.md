# dbt/

Transforma o schema `app` (operacional) no schema `analytics`, que é o único que o agente lê.

```bash
docker compose --profile tools run --rm dbt build     # roda os modelos e os testes
```

- `models/staging/`: views em `analytics_staging`. Só limpeza e tipagem, uma por tabela de origem. `stg_leads` junta o histórico do CRM com os leads criados pelo agente.
- `models/marts/`: tabelas em `analytics`.
  - `dim_modelo`: catálogo com tarifas, contagem de frota e uma coluna `nome_busca` com índice trigram.
  - `dim_filial`, `dim_cliente` (sem CNPJ nem contato), `dim_vendedor` (com conversão de 90 dias e leads em aberto).
  - `fct_disponibilidade`: unidades por modelo e filial, utilização e data da próxima liberação.
  - `fct_contratos`, `fct_receita_mensal`, `fct_desempenho_vendedor`, `fct_funil_leads`, `fct_renovacoes`, `fct_seminovos`.
- `tests/`: testes de consistência que cruzam tabelas. O valor do contrato tem que bater com a soma dos itens, e frota "locada" precisa ter contrato ativo.
- `macros/`: `generate_schema_name` (para usar o nome exato do schema, sem prefixo) e dois testes genéricos.

A receita é reconhecida no mês de início do contrato. É uma simplificação: em produção, o certo seria ratear pelo período.

O `+grants` no `dbt_project.yml` garante que o papel `agent_runtime` continue com SELECT mesmo depois que o dbt recria as tabelas.
