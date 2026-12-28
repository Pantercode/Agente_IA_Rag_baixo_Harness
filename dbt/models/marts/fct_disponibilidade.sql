-- Disponibilidade e utilização por modelo x filial (consultada pelo agente e pelo painel).
with unidades as (
    select
        modelo_id,
        filial_id,
        count(*) filter (where status <> 'a_venda') as total_locacao,
        count(*) filter (where status = 'disponivel') as disponiveis,
        count(*) filter (where status = 'locado') as locados,
        count(*) filter (where status = 'manutencao') as manutencao,
        count(*) filter (where status = 'reservado') as reservados
    from {{ ref('stg_frota') }}
    group by 1, 2
),
liberacao as (
    select i.modelo_id, c.filial_id, min(c.fim) + 1 as proxima_liberacao
    from {{ ref('stg_itens_contrato') }} i
    join {{ ref('stg_contratos') }} c using (contrato_id)
    where c.status = 'ativo' and i.frota_id is not null
    group by 1, 2
)
select
    u.modelo_id,
    m.sku,
    m.nome as modelo_nome,
    m.categoria,
    u.filial_id,
    f.codigo as filial_codigo,
    f.nome as filial_nome,
    f.cidade as filial_cidade,
    f.uf as filial_uf,
    f.ufs_atendidas,
    u.total_locacao,
    u.disponiveis,
    u.locados,
    u.manutencao,
    u.reservados,
    case when u.total_locacao > 0
         then round(100.0 * u.locados / u.total_locacao, 1)::double else 0 end as utilizacao_pct,
    l.proxima_liberacao
from unidades u
join {{ ref('stg_modelos') }} m using (modelo_id)
join {{ ref('stg_filiais') }} f on f.filial_id = u.filial_id
left join liberacao l on l.modelo_id = u.modelo_id and l.filial_id = u.filial_id
