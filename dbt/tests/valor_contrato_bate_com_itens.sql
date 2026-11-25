-- O valor total do contrato deve ser a soma dos itens (tolerância de 1 centavo por item).
select contrato_id, valor_total, valor_itens
from {{ ref('fct_contratos') }}
where abs(valor_total - coalesce(valor_itens, 0)) > greatest(0.01 * coalesce(unidades, 1), 0.01)
