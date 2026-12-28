-- Vendedor x mês: receita, meta, atingimento, funil e tempo de resposta.
with receita as (
    select vendedor_id, mes, sum(receita) as receita, sum(contratos) as contratos
    from {{ ref('fct_receita_mensal') }}
    group by 1, 2
),
funil as (
    select
        vendedor_id,
        mes,
        count(*) as leads,
        count(*) filter (where status = 'ganho') as ganhos,
        count(*) filter (where status = 'perdido') as perdidos,
        percentile_cont(0.5) within group (order by minutos_ate_primeiro_contato) as mediana_min_resposta
    from {{ ref('fct_funil_leads') }}
    where vendedor_id is not null
    group by 1, 2
),
base as (
    select vendedor_id, mes from receita
    union
    select vendedor_id, mes from funil
)
select
    b.vendedor_id,
    v.nome as vendedor_nome,
    v.nivel,
    v.filial_id,
    b.mes,
    coalesce(r.receita, 0)::double as receita,
    coalesce(r.contratos, 0) as contratos,
    v.meta_mensal,
    round((100 * coalesce(r.receita, 0) / nullif(v.meta_mensal, 0))::numeric, 1)::double as atingimento_pct,
    coalesce(fu.leads, 0) as leads,
    coalesce(fu.ganhos, 0) as ganhos,
    case when coalesce(fu.ganhos, 0) + coalesce(fu.perdidos, 0) > 0
         then round(100.0 * fu.ganhos / (fu.ganhos + fu.perdidos), 1)::double end as conversao_pct,
    fu.mediana_min_resposta::double as mediana_min_resposta
from base b
join {{ ref('stg_vendedores') }} v using (vendedor_id)
left join receita r using (vendedor_id, mes)
left join funil fu using (vendedor_id, mes)
