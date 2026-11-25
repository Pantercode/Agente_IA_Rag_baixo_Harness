-- Um registro por contrato, com cliente, vendedor, filial e categorias envolvidas.
with itens as (
    select
        i.contrato_id,
        array_agg(distinct coalesce(m.categoria, 'treinamento')) as categorias,
        array_agg(distinct m.sku) filter (where m.sku is not null) as skus,
        sum(i.quantidade) as unidades,
        sum(i.valor_item) as valor_itens
    from {{ ref('stg_itens_contrato') }} i
    left join {{ ref('stg_modelos') }} m using (modelo_id)
    group by 1
)
select
    c.contrato_id,
    c.tipo,
    c.status,
    c.inicio,
    c.fim,
    c.dias,
    c.mes,
    c.valor_total,
    c.status in ('ativo', 'encerrado') as gera_receita,
    c.cliente_id,
    cl.razao_social,
    cl.segmento,
    cl.porte,
    cl.uf as cliente_uf,
    c.vendedor_id,
    v.nome as vendedor_nome,
    c.filial_id,
    f.codigo as filial_codigo,
    i.categorias,
    i.skus,
    i.unidades,
    i.valor_itens
from {{ ref('stg_contratos') }} c
join {{ ref('stg_clientes') }} cl on cl.cliente_id = c.cliente_id
join {{ ref('stg_vendedores') }} v on v.vendedor_id = c.vendedor_id
join {{ ref('stg_filiais') }} f on f.filial_id = c.filial_id
left join itens i on i.contrato_id = c.contrato_id
