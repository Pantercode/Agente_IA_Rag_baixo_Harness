-- Perfil do vendedor + sinais usados pelo roteamento (conversão e carga).
with conv as (
    select
        vendedor_id,
        count(*) filter (where status = 'ganho') as ganhos_90d,
        count(*) filter (where status in ('ganho', 'perdido')) as fechados_90d
    from {{ ref('fct_funil_leads') }}
    where criado_em >= now() - interval '90 days'
    group by 1
),
abertos as (
    select vendedor_id, count(*) as leads_abertos
    from {{ ref('fct_funil_leads') }}
    where em_aberto
    group by 1
),
mes_atual as (
    select vendedor_id, sum(receita) as receita_mes_atual
    from {{ ref('fct_receita_mensal') }}
    where mes = date_trunc('month', current_date)::date
    group by 1
)
select
    v.*,
    f.codigo as filial_codigo,
    f.regiao,
    coalesce(c.ganhos_90d, 0) as ganhos_90d,
    coalesce(c.fechados_90d, 0) as fechados_90d,
    case when coalesce(c.fechados_90d, 0) >= 5
         then round(c.ganhos_90d::numeric / c.fechados_90d, 3)::double else 0.2 end as conversao_90d,
    coalesce(a.leads_abertos, 0) as leads_abertos,
    coalesce(m.receita_mes_atual, 0) as receita_mes_atual
from {{ ref('stg_vendedores') }} v
join {{ ref('stg_filiais') }} f using (filial_id)
left join conv c using (vendedor_id)
left join abertos a using (vendedor_id)
left join mes_atual m using (vendedor_id)
