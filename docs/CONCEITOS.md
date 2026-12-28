# Conceitos de agentes e RAG neste projeto

Um mapa para quem está estudando. Cada item diz o que é, por que importa e onde está no código. No fim, o que ficou de fora.

## Recuperação (RAG)

**Chunking por estrutura.** Cortar o texto onde o autor mudou de assunto (títulos) costuma recuperar melhor do que cortar a cada N caracteres. Seção pequena vira um chunk só; seção grande é dividida por parágrafo, com sobreposição para não perder contexto na borda. → `ingestion/chunking.py`

**Cabeçalho contextual no chunk.** Um trecho como "até 48 horas" não diz nada sozinho. Prefixar `[Política de Locação > Cancelamento]` melhora o embedding e deixa a citação legível. → `chunk_document()` em `ingestion/chunking.py`

**Busca híbrida.** Embedding acerta sinônimo e paráfrase. A busca por termos acerta código de produto, número e termo exato ("TE-10", "NR-35", "S10"). Uma cobre o ponto cego da outra. → `agent/retrieval.py`

**Reciprocal Rank Fusion.** As duas buscas produzem notas em escalas diferentes, então somar nota não faz sentido. O RRF usa só a posição: `1/(k + posição)`. Documento bem colocado nas duas listas sobe. → `rrf_fuse()` em `agent/retrieval.py`

**BM25 com radicais.** Pergunta em linguagem natural quase nunca contém todas as palavras do texto. Cada termo que aparece soma pontos, e termo raro vale mais. As palavras são reduzidas ao radical, então "locações" encontra "locação". → `bm25()` em `core/text.py`

**Reranking com cross-encoder.** Embedding compara vetores calculados separadamente. O cross-encoder lê pergunta e trecho juntos, é mais preciso e mais lento, então roda só sobre os 20 candidatos. Está desligado por padrão. → `RERANKER_MODEL`, `agent/retrieval.py`

**Filtro por metadado.** Pergunta sobre especificação só precisa olhar ficha técnica. → parâmetro `tipos` em `buscar_conhecimento`

**Reescrita da pergunta.** "E a de 12 m?" não serve como consulta. O classificador reescreve a pergunta para ela fazer sentido sem o histórico, e é essa versão que vai para o cache e para a busca. → `agent/classifier.py`

**Indexação incremental.** O indexador reprocessa só o que mudou (hash do conteúdo) e reprocessa tudo quando muda o modelo de embedding. → `ingestion/indexer.py`

**Gerar conhecimento a partir de dados estruturados.** As fichas técnicas são texto gerado do catálogo, incluindo respostas prontas ("passa em porta de 80 cm: sim"). Assim, perguntas sobre produto funcionam tanto pela busca quanto pela ferramenta. → `ficha_tecnica()` em `ingestion/indexer.py`, `domain/produto.py`

## Agente

**Harness mínimo.** O grafo é pequeno e explícito: dá para ler em uma tela e saber exatamente o que pode acontecer. Nada de agente que planeja livremente. → `agent/graph.py`

**Limite de passos.** Sem limite, um modelo confuso fica chamando ferramenta em loop. Depois de 5 passos, o grafo força uma resposta final com as ferramentas desligadas. → `r_ferramentas()` e `n_responder()`

**Function calling com schema validado.** O modelo propõe a chamada e o Pydantic valida antes de tocar no banco. Argumento inválido volta como erro para o modelo, não como exceção. → `executar()` em `agent/tools.py`

**O modelo decide, o código calcula.** LLM é ruim em aritmética e em regra de negócio com muitos casos. Tarifa, recomendação técnica, score e roteamento são funções puras; o modelo só escolhe qual chamar e explica o resultado. → `domain/`

**Saída estruturada.** Classificação de intenção usa `response_schema` com Pydantic, então a resposta sempre tem o formato esperado. → `GeminiLLM.structured()` em `core/llm.py`

**Roteamento por intenção.** Saudação e pergunta fora do escopo não chamam o modelo grande. Pergunta estática passa pelo cache antes. Isso corta custo e latência. → `r_classificar()` em `agent/graph.py`

**Modelos diferentes por tarefa.** Classificação, resumo e briefing usam o modelo rápido e barato; a conversa com ferramentas usa o modelo principal. → `LLM_FAST_MODEL`, `LLM_MODEL`

**Memória.** Uma janela curta das últimas mensagens, mais o resumo das antigas quando a conversa cresce. Evita estourar contexto sem esquecer o que o cliente já disse. → `agent/memory.py`

**Interface gerada pelas ferramentas.** O resultado de algumas ferramentas vai para o front como dado, e o front desenha o componente certo (orçamento, comparativo, régua). O texto do modelo não precisa descrever tabela. → `ARTEFATOS_VISUAIS` em `agent/graph.py`, `frontend/src/Artefatos.tsx`

**Streaming de progresso.** O usuário vê "Consultando sistemas" enquanto espera. → `AgentService.stream()`, `/api/chat/stream`

**Humano no circuito.** O agente não fecha negócio. Ele qualifica, resume e entrega para uma pessoa, com prioridade e prazo. → `agent/handoff.py`

**Fila com concorrência segura.** Duas conversas podem pedir vendedor no mesmo milissegundo. As transações de escrita rodam uma por vez, e a trava é obtida antes de a transação começar, para que ela já veja o que a anterior gravou. → `core/db.py`, `agent/fila.py`

## Cache

**Cache semântico.** Perguntas parecidas ("aluga para CPF?" e "vocês alugam para pessoa física?") reaproveitam a resposta se a similaridade passar de 0,92. → `agent/cache.py`

**O que não pode ir para o cache.** Preço, disponibilidade e dados do usuário mudam ou são pessoais. Só entra resposta de intenção estática, com fonte da base, sem erro de ferramenta, para usuário não logado. → `_cacheavel()` e `n_salvar()` em `agent/graph.py`

**Expiração.** Coluna `expira_em` filtrada na consulta; as entradas vencidas são apagadas quando uma nova é gravada. → `agent/cache.py`

## Segurança

**Identidade fora do alcance do modelo.** Quem é o usuário vem do token assinado. Se `cliente_id` fosse argumento de ferramenta, bastaria o usuário escrever "sou o cliente 42". → `agent/context.py`, `tests/test_seguranca.py`

**RBAC em duas camadas.** O modelo só recebe o schema das ferramentas do papel dele, e o executor confere de novo antes de rodar. → `specs_para()` e `executar()`

**Prompt injection por documento.** Texto recuperado pode conter instruções. O resultado da ferramenta diz explicitamente que aquilo é dado, e o prompt de sistema manda ignorar ordens vindas de ferramentas. → `buscar_conhecimento`, `agent/prompts.py`

**Sem SQL gerado pelo modelo.** Todas as consultas são fixas e parametrizadas. → `agent/tools.py`

**Agente longe dos dados brutos.** Nenhuma consulta do agente ou da API toca o schema `app`, onde ficam CNPJ e e-mail. O DuckDB não tem papéis por usuário, então quem garante é um teste, e não o banco: é uma proteção mais fraca que um GRANT. → `tests/test_seguranca.py`

**Minimização de dados.** `dim_cliente` não tem CNPJ nem contato. → `dbt/models/marts/dim_cliente.sql`

**Rate limit e limites de entrada.** Pergunta com tamanho máximo, número de mensagens por minuto. → `backend/ratelimit.py`, `backend/schemas.py`

## Dados

**Camada semântica com dbt.** O agente consulta tabelas pensadas para ele, com nomes claros e testes de qualidade. Ele não lê tabela operacional crua. → `dbt/models/marts/`

**Testes de dados.** Se o valor do contrato não bater com os itens, o build falha antes de o agente responder errado. → `dbt/tests/`

**Dados sintéticos coerentes.** Frota locada tem contrato ativo, a conversão varia por senioridade e a receita tem sazonalidade. Dado aleatório sem coerência gera painel sem sentido. → `ingestion/seed.py`

## Avaliação e observabilidade

**Dataset dourado.** São perguntas com o comportamento esperado: intenção, ferramenta, fonte e fato. Uma parte é gerada do catálogo com gabarito exato. → `evals/perguntas.py`

**Métricas por camada.** Quando a resposta sai errada, a pergunta é onde quebrou: intenção (classificador), hit@5/MRR (busca), ferramenta (agente), fato (resposta). Medir cada camada mostra onde mexer. → `evals/run_eval.py`

**LLM como juiz.** O Ragas mede fidelidade às fontes e relevância, que checagem por palavra-chave não pega. → suíte `ragas`

**Métricas de negócio.** No fim, o que importa é se o cliente encaminhado fecha mais que a média do CRM, e se o prazo de contato foi cumprido. → `/api/painel/qualidade`

**Feedback do usuário.** O 👍/👎 vai para o banco e para o Langfuse como score do trace. → `/api/feedback`

**Tracing.** Cada nó do grafo vira um span no Langfuse, com tokens por geração. → `agent/tracing.py`

**Testes sem rede.** Fakes de LLM e de embedding permitem testar o grafo inteiro no CI sem custo. → `core/llm.py`, `tests/test_grafo.py`

## O que ficou de fora, e por quê

- **Fine-tuning.** Com RAG, ferramentas e dataset de avaliação, o ganho não compensa o custo de manter um modelo próprio. Faria sentido se o eval mostrasse erro sistemático de estilo ou de formato que prompt não resolve.
- **HyDE e multi-query.** Gerar respostas hipotéticas ou várias versões da pergunta melhora o recall em bases grandes e ambíguas. Esta base é pequena e bem estruturada, e a reescrita autônoma já resolve a maior parte. Se o hit@5 cair com o crescimento da base, é o próximo passo.
- **GraphRAG.** Útil quando a resposta depende de ligar muitas entidades. Aqui as relações (modelo, filial, contrato) já estão no banco relacional e são acessadas pelas ferramentas.
- **Multiagente.** Um agente com ferramentas bem definidas resolve o problema. Vários agentes conversando entre si aumentam custo, latência e pontos de falha.
- **Guard model separado.** Um classificador dedicado de segurança (Llama Guard, por exemplo) seria a próxima camada para tráfego público alto. Hoje, a intenção `fora_do_escopo`, o RBAC e a ausência de SQL livre cobrem os riscos principais.
- **Streaming token a token.** O stream atual é por etapa. Token a token exige outra forma de chamar o modelo no nó `agente` e complica a montagem dos artefatos.
- **Cache de prompt do provedor.** O prompt de sistema é curto. Passa a valer a pena se ele crescer com exemplos few-shot.
