# Política de Segurança

## Como relatar uma vulnerabilidade

Não abra issue pública. Use **Security → Report a vulnerability** (GitHub Private Vulnerability Reporting) neste repositório. Respondemos em até 5 dias úteis.

Interessam especialmente:

- *prompt injection* que faça o agente chamar ferramentas fora do papel do usuário ou vazar dados de outro cliente ou vendedor;
- bypass da sessão assinada (HMAC) ou do RBAC das ferramentas;
- SQL injection em qualquer ferramenta;
- vazamento de dados internos (vendas, metas) para visitantes.

## Controles existentes

| Ameaça | Controle | Onde |
|---|---|---|
| Modelo pede ferramenta indevida | RBAC em duas camadas (schema exposto e executor) | `agent/tools.py` |
| Modelo forja identidade | `cliente_id` e `vendedor_id` só vêm do token | `agent/context.py`, `backend/auth.py` |
| SQL gerado pelo modelo | Proibido: SQL fixo e parametrizado | `agent/tools.py` |
| Conteúdo recuperado com instruções | Marcado como dado, com regra explícita no prompt | `agent/prompts.py` |
| Acesso a dados brutos | Consultas só aos marts, conferido por teste (o DuckDB não tem papéis por usuário) | `tests/test_seguranca.py` |
| Abuso / custo | Rate limit, limite de passos, tamanho máximo da pergunta | `backend/ratelimit.py`, `agent/graph.py` |
| Condição de corrida na fila | Transações de escrita serializadas | `core/db.py` |

## Em produção

- Troque o login de demonstração (`DEMO_MODE=false`) por OIDC ou JWT do seu provedor de identidade.
- Gere um `SESSION_SECRET` forte. Com `DEMO_MODE=false`, a API não inicia com o valor padrão.
- Coloque a API atrás de TLS e use um rate limit distribuído (Redis) quando houver múltiplas réplicas.
