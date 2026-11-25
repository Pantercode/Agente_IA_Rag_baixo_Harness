# evals/

Medição de qualidade do agente.

- `perguntas.py`: o banco de perguntas. Uma parte foi escrita à mão (políticas, normas, recomendação, orçamento, encaminhamento, uso interno, fora do escopo, tentativa de injeção de prompt). A outra parte é gerada do catálogo, com o gabarito calculado da própria ficha técnica.
- `gerar_dataset.py`: grava `dataset.jsonl`, que é útil para olhar o conjunto ou levar para outra ferramenta.
- `run_eval.py`: roda as suítes e grava o resultado em `resultados/` e na tabela `agent.avaliacoes`, que alimenta o painel do gestor.

```bash
python -m evals.run_eval --suites intencao retrieval
python -m evals.run_eval --suites agente --limite 40 --tema produto
python -m evals.run_eval --suites ragas --limite 20
```

| Suíte | Mede | Custo |
|---|---|---|
| `intencao` | % de intenções classificadas certo | baixo (modelo rápido, uma chamada por pergunta) |
| `retrieval` | hit@5 e MRR do documento esperado | só embeddings |
| `agente` | chamou a ferramenta esperada? a resposta contém o fato do gabarito? | uma conversa completa por pergunta |
| `ragas` | faithfulness, answer relevancy, context precision | o mais caro, com o LLM como juiz |

O cache semântico fica desligado por padrão durante o eval (`--com-cache` liga), senão o segundo run mede respostas memorizadas.

`deve_conter` é uma checagem simples: pelo menos um dos termos precisa aparecer na resposta, sem considerar acento nem maiúscula. Ela pega erro de fato, mas não pega uma resposta certa escrita de um jeito inesperado. Por isso existe a suíte Ragas.

Quando aparecer uma resposta ruim em produção, transforme o caso numa pergunta nova aqui. É assim que o dataset cresce.
