# Atalhos (Linux/macOS/WSL). No Windows sem make, rode os comandos da direita.
# A API precisa estar parada para `banco`: o DuckDB aceita um processo escritor por vez.
.PHONY: instalar banco api front teste integracao eval docker

instalar:      ## dependências de Python e do front
	pip install -e ".[dev]"
	npm --prefix frontend ci

banco:         ## recria o banco DuckDB do zero (dados, dbt e base de conhecimento)
	python -m db.preparar --recriar

api:           ## API em http://localhost:8000
	uvicorn backend.main:app --reload

front:         ## front em http://localhost:5173, com proxy para a API
	npm --prefix frontend run dev

teste:         ## testes unitários (sem rede, sem banco)
	pytest

integracao:    ## testes numa cópia do banco
	pytest -m integration

eval:          ## avaliação rápida: intenção + recuperação
	python -m evals.run_eval --suites intencao retrieval

docker:        ## tudo num container em http://localhost:8000
	docker compose up -d --build
