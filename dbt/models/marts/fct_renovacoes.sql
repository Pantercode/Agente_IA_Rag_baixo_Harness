-- Contratos de locação ativos que vencem nos próximos 45 dias: oportunidade de renovação.
select
    c.contrato_id,
    c.cliente_id,
    c.razao_social,
    c.segmento,
    c.vendedor_id,
    c.vendedor_nome,
    c.filial_codigo,
    c.skus,
    c.categorias,
    c.unidades,
    c.valor_total,
    c.fim,
    (c.fim - current_date) as dias_para_vencer
from {{ ref('fct_contratos') }} c
where c.tipo = 'locacao'
  and c.status = 'ativo'
  and c.fim between current_date and current_date + 45
