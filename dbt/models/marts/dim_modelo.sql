with frota as (
    select
        modelo_id,
        count(*) filter (where status <> 'a_venda') as unidades_locacao,
        count(*) filter (where status = 'disponivel') as unidades_disponiveis,
        count(*) filter (where status = 'a_venda') as seminovas_a_venda
    from {{ ref('stg_frota') }}
    group by 1
),
novos as (
    select modelo_id, sum(quantidade) as novas_em_estoque
    from {{ ref('stg_estoque_novos') }}
    group by 1
)
select
    m.*,
    coalesce(f.unidades_locacao, 0) as unidades_locacao,
    coalesce(f.unidades_disponiveis, 0) as unidades_disponiveis,
    coalesce(f.seminovas_a_venda, 0) as seminovas_a_venda,
    coalesce(n.novas_em_estoque, 0)::int as novas_em_estoque,
    lower(strip_accents(m.sku || ' ' || m.nome || ' ' || replace(m.categoria, '_', ' ') || ' ' || m.energia)) as nome_busca
from {{ ref('stg_modelos') }} m
left join frota f using (modelo_id)
left join novos n using (modelo_id)
where m.ativo
