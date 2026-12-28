# Subir na Vercel

O projeto sobe como uma aplicação FastAPI só, que também serve as telas. O banco é um arquivo [DuckDB](https://duckdb.org) gerado durante o build. Não há servidor de banco para contratar.

## Passo a passo

1. Suba o repositório para o GitHub.
2. Em [vercel.com/new](https://vercel.com/new), importe o repositório. Deixe a raiz do projeto como está (`./`); a configuração vem de `vercel.json` e de `[tool.vercel]` no `pyproject.toml`.
3. Clique em **Deploy**. Nenhuma variável é obrigatória: sem chave, o app sobe no **modo demonstração**.

O build roda `scripts/build_vercel.py`, que compila o React e chama `python -m db.preparar --recriar` (esquema, dados sintéticos, `dbt build` com testes e índice do RAG). Se um teste de dados falhar, a versão não é publicada.

## Ligar o Gemini

Em **Settings > Environment Variables**, crie `GEMINI_API_KEY` e faça um novo deploy. Com a chave presente, o app usa o Gemini nas respostas e nos embeddings. O novo deploy é necessário porque o índice é gerado no build.

| Variável | Quando usar |
|---|---|
| `GEMINI_API_KEY` | Respostas com IA |
| `HANDOFF_WEBHOOK_URL` | Receber cada cliente encaminhado no Slack, Teams ou n8n |
| `DEMO_MODE=false` e `SESSION_SECRET` | Desligar o login de demonstração. Sem segredo próprio, a API não inicia |

## O que não fica gravado

O disco da Vercel é somente leitura. Ao iniciar, cada instância copia o banco para `/tmp` e grava ali conversas, leads, fila e avaliações. **Esses dados somem quando a instância é desligada ou em um novo deploy, e uma instância não vê os dados da outra.** Catálogo, preços, estoque e base de conhecimento não são afetados.

Para demonstração, isso basta. Para operar com clientes reais, escolha um caminho antes:

- configure `HANDOFF_WEBHOOK_URL`, para que nenhum lead encaminhado se perca; ou
- leve o schema `agent` para um banco com servidor. O acesso está concentrado em `core/db.py`.

O limite de mensagens por minuto também é contado por instância.

## Dados com data

Contratos e receita são gerados em relação ao dia do build. Depois de algumas semanas, "receita do mês" fica vazia. Um novo deploy atualiza tudo.

## MCP da Vercel

O `.mcp.json` já aponta para `https://mcp.vercel.com`. No Claude Code, rode `/mcp`, escolha **vercel** e autorize. A partir daí dá para consultar projetos, deploys e logs pela conversa.
