# core/

Infra compartilhada por todos os outros pacotes.

- `config.py`: todas as configurações, lidas do ambiente ou do `.env` (pydantic-settings). Se precisar de um número mágico novo, ele entra aqui.
- `db.py`: dois pools de conexão. `owner_pool` usa o dono do banco (seed, escrita do app). `agent_pool` usa o papel restrito do agente. Os dois registram o tipo `vector` do pgvector.
- `llm.py`: interface neutra de LLM e embeddings (`Msg`, `ToolSpec`, `LLMResult`). Tem a implementação do Gemini (com retry em 429/5xx e preservação das thought signatures no function calling) e dois fakes: `HashEmbedder` (embedding determinístico por hashing de palavras) e `ScriptedLLM` (devolve respostas programadas).
- `text.py`: normalização sem acento, palavras-chave sem stopwords e montagem segura de `tsquery`.
- `logging.py`: structlog em JSON.

## Trocar de provedor

O grafo só conhece a interface `LLM` de `llm.py`. Para usar outro modelo, implemente `chat()` e `structured()` numa classe nova e devolva ela em `get_llm()`. O resto não muda.

`LLM_PROVIDER=fake` e `EMBEDDINGS_PROVIDER=fake` fazem tudo rodar sem rede, o que é útil para CI e para mexer no front sem gastar token.
