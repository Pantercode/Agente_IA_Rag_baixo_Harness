{{ config(post_hook="create index on {{ this }} using gin (nome_busca gin_trgm_ops)") }}

with frota as (
    select
        modelo_id,
        count(*) filter (where status <> 'a_venda') as unidades_locacao,
        count(*) filter (where status = 'disponivel') as unidades_disponiveis
    from {{ ref('stg_frota') }}
    group by 1
)
select
    m.*,
    coalesce(f.unidades_locacao, 0) as unidades_locacao,
    coalesce(f.unidades_disponiveis, 0) as unidades_disponiveis,
    lower(public.f_unaccent(m.sku || ' ' || m.nome || ' ' || replace(m.categoria, '_', ' ') || ' ' || m.energia)) as nome_busca
from {{ ref('stg_modelos') }} m
left join frota f using (modelo_id)
where m.ativo
