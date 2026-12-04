# Subir no Render

O projeto sobe como um serviço web (Docker) no Render, com o Postgres no [Neon](https://neon.tech). O `render.yaml` na raiz descreve o serviço.

> Por que Neon e não o Postgres do Render? O Postgres grátis do Render expira em 30 dias. O plano grátis do Neon não expira, é open source e já traz `vector`, `pg_trgm`, `unaccent` e `pgcrypto`.

## 1. Criar o banco no Neon

1. Crie uma conta em neon.tech e um projeto com **Postgres 16**, região **AWS São Paulo (sa-east-1)**, banco `altivo`.
2. Em **Connect**, desligue **Connection pooling** e copie a connection string. Ela tem esta forma:
   `postgresql://usuario:senha@ep-xxxx.sa-east-1.aws.neon.tech/altivo?sslmode=require`
   Use a conexão **direta** (host sem `-pooler`): o pooler do Neon roda em modo transação, e a fila usa lock e configurações de sessão.

Não é preciso migrar dados: a cada início, o container recria o que falta.

## 2. Subir o serviço no Render

1. Suba o repositório para o GitHub.
2. No Render: **New > Blueprint**, escolha o repositório. O Render pede `DATABASE_URL`: cole a string do Neon. Ele cria o serviço `altivo`.
   - Já tem o serviço criado? Vá em **altivo > Environment** e troque o `DATABASE_URL` pela string do Neon.
3. Aguarde o deploy. O build compila o React e instala a API e o dbt, e leva alguns minutos. A cada início, o container roda `scripts/iniciar.sh`:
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
- **pg_cron opcional.** Se a extensão não estiver disponível, a migration 006 segue, e o cache expirado continua ignorado pelo filtro `expira_em > now()`.
- **Papel restrito do agente.** O script cria o papel `agent_runtime` (o Neon permite). Se o provedor não permitir, o agente usa o usuário principal e o log registra um aviso. Nesse caso, o isolamento do schema `app` deixa de valer no banco, mas continua valendo no código: as ferramentas só consultam `analytics`, `knowledge` e `agent`.
- **IP real do cliente.** O uvicorn roda com `--proxy-headers`, então o rate limit enxerga o IP de quem acessa e não o do proxy do Render.

## Limites do plano gratuito

- O serviço do Render dorme depois de 15 minutos sem acesso. O primeiro acesso seguinte leva cerca de 1 minuto para acordar.
- O Neon grátis tem 0,5 GB e suspende o banco após 5 minutos sem uso; a primeira consulta depois disso leva alguns segundos. Não expira.
- 512 MB de RAM bastam para a API. O reranker (`RERANKER_MODEL`) não cabe: deixe-o desligado nesse plano.
