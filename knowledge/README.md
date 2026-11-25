# knowledge/

A base de conhecimento do RAG, em markdown. A empresa é fictícia, então todo o texto foi escrito para o projeto.

Cada arquivo começa com um front matter:

```markdown
---
titulo: Política de Locação
tipo: politica
---
```

`tipo` vira filtro na busca (`politica`, `faq`, `guia_tecnico`, `treinamento`, `institucional`). As fichas técnicas dos equipamentos não ficam aqui: são geradas do catálogo na indexação, com tipo `ficha_tecnica`.

Para editar:

- Use títulos (`##`, `###`) para separar assuntos. O chunking corta por título.
- No FAQ, cada pergunta é um `###`. Isso garante um chunk por pergunta, que é o que melhor funciona para FAQ.
- Escreva números do jeito que o cliente pergunta ("48 horas", "R$ 290"). Isso ajuda a busca por palavra-chave.
- Depois de salvar, rode `python -m ingestion index`. Só o arquivo alterado é reprocessado.

Se acrescentar algo que o agente deveria saber responder, acrescente também uma pergunta em `evals/perguntas.py`.
