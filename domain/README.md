# domain/

Regras de negócio em Python puro: não fazem I/O, não chamam LLM e não acessam banco. Recebem dicionários e devolvem dicionários. Por isso são as partes mais fáceis de testar e as que menos podem errar.

| Arquivo | O que calcula |
|---|---|
| `tarifas.py` | Menor custo para cobrir N dias combinando mensal, semanal e diária (programação dinâmica, pode "sobrar" dias se sair mais barato), mais descontos por volume e frete por faixa de peso. |
| `vendas.py` | Compra de máquina nova ou seminova (descontos, frete, parcela) e a comparação entre alugar e comprar, com as premissas no topo do arquivo. |
| `recomendacao.py` | Filtra os modelos que não servem (altura, alcance, capacidade, largura de acesso, piso, diesel em local fechado) e ordena os que sobram. Devolve motivos e alertas de segurança. |
| `produto.py` | Respostas prontas derivadas da ficha: passa em porta de 80 cm, quantas pessoas cabem, pode usar em local fechado, que treinamento exige etc. |
| `scoring.py` | Score de lead de 0 a 100 com os componentes separados, e a prioridade/SLA do encaminhamento. |
| `roteamento.py` | Qual vendedor recebe o lead, quando o lead vai para a fila e quem da fila um vendedor recém-liberado deve puxar. |

Os números de referência (peso de uma pessoa com EPI, 90 kg; vagas simultâneas igual a um terço da capacidade diária; limites de ticket para sênior e key account) estão no topo de cada arquivo ou em `core/config.py`.

Testes: `tests/test_tarifas.py`, `tests/test_recomendacao_produto.py`, `tests/test_roteamento_fila.py`.
