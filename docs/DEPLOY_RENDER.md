# Subir no Render

O projeto sobe como um serviço web (Docker) e um Postgres. O `render.yaml` na raiz descreve os dois.

## Passo a passo

1. Suba o repositório para o GitHub.
2. No Render: **New > Blueprint**, escolha o repositório e confirme. O Render cria o banco `altivo-db` e o serviço `altivo`.
3. Aguarde o primeiro deploy. O build compila o React e instala a API e o dbt, e leva alguns minutos. A cada início, o container roda `scripts/iniciar.sh`:
   - aplica as migrations;
   - gera os dados sintéticos, só se o banco estiver vazio;
   - roda o `dbt build`;
   - indexa a base de conhecimento, só o que mudou;
   - sobe a API, que também serve as telas.
4. Abra a URL do serviço (algo como `https://altivo.onrender.com`). Ele começa no **modo demonstração**, sem chave.

## Ligar o Gemini

Em **altivo > Environment**:

| Variável | Valor |
|---|---|
| `GEMINI_API_KEY` | sua chave (começa com `AIza`) |
| `LLM_PROVIDER` | `gemini` |
| `EMBEDDINGS_PROVIDER` | `gemini` |

Salve. O Render reinicia o serviço, e o indexador percebe a troca de modelo de embedding, reindexa tudo e limpa o cache.

## O que muda em relação ao ambiente local

- **Front e API no mesmo endereço.** A FastAPI serve o React compilado (`frontend/dist`), então não há CORS nem proxy.
- **Sem pg_cron.** O Postgres gerenciado do Render não tem essa extensão. A migration 006 detecta isso e segue, e o cache expirado continua ignorado pelo filtro `expira_em > now()`.
- **Papel restrito do agente.** O script tenta criar o papel `agent_runtime`. Se o provedor não permitir, o agente usa o usuário principal e o log registra um aviso. Nesse caso, o isolamento do schema `app` deixa de valer no banco, mas continua valendo no código: as ferramentas só consultam `analytics`, `knowledge` e `agent`.
- **IP real do cliente.** O uvicorn roda com `--proxy-headers`, então o rate limit enxerga o IP de quem acessa e não o do proxy do Render.

## Limites do plano gratuito

- O serviço dorme depois de 15 minutos sem acesso. O primeiro acesso seguinte leva cerca de 1 minuto para acordar.
- O Postgres gratuito tem 1 GB e expira em 30 dias. Para uso contínuo, mude o `plan` no `render.yaml`.
- 512 MB de RAM bastam para a API. O reranker (`RERANKER_MODEL`) não cabe: deixe-o desligado nesse plano.
