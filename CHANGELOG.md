# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e [SemVer](https://semver.org/lang/pt-BR/).

## [2.0.0] - 2026-12-28

### Adicionado
- Venda de máquinas novas, além de aluguel e seminovos: preço, estoque por filial, contratos e receita por tipo no painel.
- Ferramentas `simular_compra` e `alugar_ou_comprar`; leads com modalidade (locação ou compra).
- Deploy na Vercel e MCP da Vercel.

### Alterado
- Banco: de PostgreSQL para DuckDB, gerado por `python -m db.preparar`.
- Marts do dbt passam a ser views.

### Removido
- Render, Neon, pgvector, pg_cron e o papel de banco `agent_runtime`.

## [1.0.0] - 2026-11-24

### Adicionado
- Agente LangGraph com harness mínimo: classificar, checar cache, agente, ferramentas, responder e salvar.
- 16 ferramentas com RBAC por papel (visitante, cliente, vendedor, gestor).
- Busca híbrida (pgvector HNSW + full-text) com RRF e reranker opcional.
- Cache semântico com TTL e expiração via pg_cron.
- Memória curta com resumo progressivo.
- Motores determinísticos: tarifação, recomendação técnica, respostas rápidas de produto, score de lead e roteamento.
- Fila de atendimento humano com capacidade por vendedor e despacho automático ao finalizar.
- Camada dbt com marts e testes de qualidade de dados.
- API FastAPI com SSE, sessão assinada, rate limit e painel comercial.
- Frontend React com régua de altura, componentes gerados pelas ferramentas e painel de qualidade.
- 279 perguntas de avaliação e suítes de intenção, recuperação, ponta a ponta e Ragas.
- CI com lint, testes unitários, integração com Postgres e dbt, e build do frontend.
