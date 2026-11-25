# Atalhos (Linux/macOS/WSL). No Windows sem make, rode os comandos da direita.
.PHONY: up dados dbt tudo teste integracao eval eval-completo logs down limpar

up:            ## sobe banco, API e frontend
	docker compose up -d --build

dados:         ## gera dados sintéticos e indexa a base de conhecimento
	docker compose run --rm api python -m ingestion all

dbt:           ## constrói e testa os marts
	docker compose --profile tools run --rm dbt build

tudo: up dados dbt  ## ambiente completo do zero

teste:         ## testes unitários (sem rede, sem banco)
	docker compose run --rm api pytest

integracao:    ## testes com Postgres real
	docker compose run --rm -e EMBEDDINGS_PROVIDER=fake -e LLM_PROVIDER=fake api pytest -m integration

eval:          ## avaliação rápida: intenção + recuperação
	docker compose run --rm api python -m evals.run_eval --suites intencao retrieval

eval-completo: ## ponta a ponta + Ragas (usa mais tokens)
	docker compose run --rm api python -m evals.run_eval --suites agente ragas --limite 40

logs:
	docker compose logs -f api

down:
	docker compose down

limpar:        ## apaga containers E o volume do banco
	docker compose down -v
