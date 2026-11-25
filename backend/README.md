# backend/

API em FastAPI. Documentação interativa em `/docs` quando estiver rodando.

| Arquivo | Conteúdo |
|---|---|
| `main.py` | Cria o app, CORS, middleware de request id, `/api/health`, `/api/me` e o login de demonstração. |
| `routes_chat.py` | `POST /api/chat`, `POST /api/chat/stream` (SSE) e `POST /api/feedback`. |
| `routes_painel.py` | Painel comercial, fila, handoffs (assumir/finalizar), status do atendimento para o cliente e o endpoint de qualidade. |
| `auth.py` | Token assinado com HMAC-SHA256 contendo papel, id e expiração. As dependências `exigir_interno` e `exigir_gestor` ficam aqui. |
| `ratelimit.py` | Janela deslizante em memória, por usuário ou por IP. |
| `schemas.py` | Modelos de entrada e saída. |

## Sessão

Sem header `Authorization`, a requisição é tratada como visitante. Com token inválido ou expirado, a resposta é 401. A API não rebaixa um token inválido para visitante sem avisar.

O login de demonstração (`/api/auth/demo`) só existe com `DEMO_MODE=true`. Em produção, troque por OIDC: o resto do código só depende de `Sessao(papel, usuario_id)`.

## Rodar fora do Docker

```bash
uvicorn backend.main:app --reload
```

Precisa de `DATABASE_URL` e `AGENT_DATABASE_URL` apontando para um Postgres com as migrations aplicadas.
