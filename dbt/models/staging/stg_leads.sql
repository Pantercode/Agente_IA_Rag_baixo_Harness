-- Une o histórico do CRM com os leads gerados pelo agente.
with crm as (
    select
        'crm-' || id::varchar as lead_id,
        'crm' as origem_sistema,
        origem,
        cliente_id,
        vendedor_id,
        segmento,
        uf,
        categoria,
        valor_estimado::double as valor_estimado,
        null::int as score,
        status,
        criado_em,
        primeiro_contato_em,
        fechado_em
    from {{ source('app', 'leads') }}
),
agente as (
    select
        'agt-' || l.id::varchar as lead_id,
        'agente' as origem_sistema,
        'agente' as origem,
        l.cliente_id,
        h.vendedor_id,
        l.segmento,
        l.uf,
        l.categoria,
        l.valor_estimado::double,
        l.score::int,
        coalesce(h.resultado, l.status) as status,
        l.criado_em,
        h.aceito_em as primeiro_contato_em,
        h.concluido_em as fechado_em
    from {{ source('agent', 'leads') }} l
    left join lateral (
        select vendedor_id, aceito_em, resultado, concluido_em from {{ source('agent', 'handoffs') }} h
        where h.lead_id = l.id order by h.criado_em desc limit 1
    ) h on true
)
select * from crm
union all
select * from agente
