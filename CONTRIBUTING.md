# Como contribuir

Obrigado pelo interesse! Este projeto é uma referência aberta de agente RAG com harness mínimo. Contribuições que deixem o código mais claro, mais seguro ou mais mensurável são muito bem-vindas.

## Ambiente

```bash
cp .env.example .env            # use LLM_PROVIDER=fake e EMBEDDINGS_PROVIDER=fake para rodar sem chave
docker compose up -d --build
docker compose run --rm api python -m ingestion all
docker compose --profile tools run --rm dbt build
```

Ou, sem Docker, com Python 3.12 e um Postgres com pgvector:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pre-commit install
```

## Antes de abrir o PR

- [ ] `ruff check .` sem erros
- [ ] `pytest` passa (unitários, sem rede)
- [ ] `pytest -m integration` passa, se mexeu em SQL, ferramentas, fila ou dbt
- [ ] `dbt build` passa, se mexeu nos modelos
- [ ] Mudou prompt, ferramenta ou recuperação? Rode `python -m evals.run_eval --suites intencao retrieval` e cole o antes e depois no PR
- [ ] Nova regra de negócio vai para `domain/` (código puro e testável), não para o prompt

## Princípios do projeto

1. **O LLM decide, o código calcula.** Preço, especificação, score e roteamento saem de funções determinísticas.
2. **Identidade vem da sessão.** Nenhuma ferramenta aceita `cliente_id` ou `vendedor_id` como argumento do modelo.
3. **Menor privilégio.** O agente só lê os marts testados pelo dbt e só escreve no schema `agent`.
4. **Toda mudança no agente é medida.** Sem número de eval, não dá para saber se melhorou.

## Commits

Use mensagens no imperativo e, de preferência, [Conventional Commits](https://www.conventionalcommits.org/pt-br/), por exemplo `feat(agente): ferramenta de comparação` ou `fix(fila): despacho para itens nacionais`.
