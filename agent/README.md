# agent/

O agente em si. O código daqui só lê `analytics` e `knowledge` e só escreve em `agent`; `tests/test_seguranca.py` confere.

| Arquivo | Conteúdo |
|---|---|
| `graph.py` | O grafo LangGraph. Seis nós e três roteadores. O limite de passos e a regra de quando cachear moram aqui. |
| `tools.py` | As ferramentas, os schemas de argumento (Pydantic) e a tabela de quem pode usar o quê. `executar()` é a única porta de entrada. |
| `classifier.py` | Classifica a intenção e reescreve a pergunta sem depender do histórico. Se o LLM falhar, cai numa heurística de regex. |
| `prompts.py` | Prompt de sistema por papel (cliente ou interno) e as respostas fixas (saudação, fora do escopo). |
| `retrieval.py` | Busca vetorial + BM25, fusão por RRF, reranker opcional. |
| `cache.py` | Cache semântico. Lookup por cosseno dentro da mesma categoria. |
| `memory.py` | Conversa: janela das últimas N mensagens e resumo das antigas. |
| `handoff.py` | Encaminhamento para vendedor: roteia, gera o briefing, grava, notifica. |
| `fila.py` | Operações da fila no banco: carga dos vendedores, despacho, conclusão. Tudo em transação de escrita. |
| `context.py` | `ToolContext`: papel, usuário e conversa, vindos da sessão. |
| `deps.py` | Monta LLM, embedder, retriever, cache e memória. Os testes trocam por fakes. |
| `tracing.py` | Langfuse. Sem chave, vira no-op. |
| `service.py` | Fachada usada pela API e pelos evals: `responder()` e `stream()`. |

## Coisas que valem saber

- O modelo nunca recebe `cliente_id`. Se um dia aparecer um campo assim num schema de ferramenta, `tests/test_seguranca.py` quebra.
- Ferramenta que falha não levanta exceção para o grafo. O erro volta como dado para o modelo, que normalmente pede desculpa ou tenta outra ferramenta.
- As referências `[n]` da base de conhecimento são renumeradas em `graph.py` quando o modelo chama `buscar_conhecimento` mais de uma vez na mesma pergunta.
- Para adicionar uma ferramenta, faça três coisas: crie o modelo de argumentos e a função em `tools.py`, registre em `TOOLS` com os papéis, e se ela tiver saída visual, inclua o nome em `ARTEFATOS_VISUAIS` (`graph.py`) e um componente em `frontend/src/Artefatos.tsx`.
