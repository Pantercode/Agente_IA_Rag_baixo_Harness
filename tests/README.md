# tests/

```bash
pytest                    # unitários: sem rede e sem banco
pytest -m integration     # precisa de python -m db.preparar; usa uma cópia do banco
```

O `conftest.py` força `LLM_PROVIDER=fake` e `EMBEDDINGS_PROVIDER=fake`, então nenhum teste gasta token.

- `test_tarifas.py`, `test_vendas.py`, `test_recomendacao_produto.py`, `test_roteamento_fila.py`: as regras de `domain/`. O teste `test_gabarito_do_dataset_de_recomendacao_bate_com_o_motor` garante que o gabarito do eval e o motor não divirjam.
- `test_rag_basico.py`: RRF, chunking, BM25 e o embedder fake.
- `test_seguranca.py`: token adulterado ou expirado, RBAC das ferramentas, ausência de `cliente_id` nos schemas, nenhuma consulta ao schema `app`, rate limit.
- `test_grafo.py`: o harness inteiro com LLM roteirizado. Cobre saudação sem chamada ao modelo, cache hit, limite de passos e ferramenta negada.
- `test_integracao.py`: a busca híbrida encontra o FAQ, o cache funciona ida e volta, a memória isola usuários, e a fila lota e libera com o despacho automático.
