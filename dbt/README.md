# dbt/

Transforma o schema `app` (operacional) no schema `analytics`, que é o único que o agente lê.

```bash
python -m db.preparar     # inclui o dbt build, com os testes
```

- `models/staging/`: views em `analytics_staging`. Só limpeza e tipagem, uma por tabela de origem. `stg_leads` junta o histórico do CRM com os leads criados pelo agente.
- `models/marts/`: views em `analytics`. Um lead criado pelo agente aparece no painel sem rodar o dbt de novo.
  - `dim_modelo`: catálogo com tarifas, contagem de frota e uma coluna `nome_busca`.
  - `dim_filial`, `dim_cliente` (sem CNPJ nem contato), `dim_vendedor` (com conversão de 90 dias e leads em aberto).
  - `fct_disponibilidade`: unidades por modelo e filial, utilização e data da próxima liberação.
  - `fct_contratos`, `fct_receita_mensal`, `fct_desempenho_vendedor`, `fct_funil_leads`, `fct_renovacoes`, `fct_seminovos`, `fct_estoque_novos`.
- `tests/`: testes de consistência que cruzam tabelas. O valor do contrato tem que bater com a soma dos itens, e frota "locada" precisa ter contrato ativo.
- `macros/`: `generate_schema_name` (para usar o nome exato do schema, sem prefixo) e dois testes genéricos.

A receita é reconhecida no mês de início do contrato. É uma simplificação: em produção, o certo seria ratear pelo período.
