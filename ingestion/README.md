# ingestion/

Carga de dados. `python -m db.preparar` já chama os dois; pare a API antes de rodar:

```bash
python -m ingestion seed     # recria os dados sintéticos do schema app
python -m ingestion index    # chunk + embedding da base de conhecimento (incremental)
python -m ingestion all      # os dois
```

## seed

`catalogo.py` tem os dados mestres escritos à mão: 25 modelos com especificação e tarifa, 12 filiais, 4 treinamentos e a afinidade entre segmento de cliente e tipo de máquina.

`seed.py` gera o resto com seed fixa (42), então duas execuções produzem o mesmo banco:

- frota distribuída por filial, com peso por categoria e tamanho da filial;
- vendedores com nível, especialidade e taxa de conversão própria;
- 450 clientes, 70% com vendedor de carteira;
- estoque de máquinas novas por filial;
- 18 meses de leads e contratos com sazonalidade (dezembro e janeiro fracos, agosto forte);
- status da frota derivado dos contratos ativos. Uma unidade "locada" sempre tem contrato ativo, e o dbt testa isso.

`--keep` não apaga o que já existe.

## index

`indexer.py` junta os markdowns de `knowledge/docs/` com uma ficha técnica gerada para cada modelo do catálogo. Só reprocessa documento cujo hash mudou. O hash gravado inclui o provedor, o modelo e a dimensão do embedding: se você trocar de `fake` para `gemini`, tudo é reindexado e o cache semântico é limpo, porque vetores de modelos diferentes não se comparam.

`chunking.py` corta por seção (títulos markdown) e só divide seção grande por parágrafo, com sobreposição. Cada chunk começa com `[Documento > Seção]`, que ajuda tanto a busca quanto a citação.
