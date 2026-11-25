select
    l.lead_id,
    l.origem_sistema,
    l.origem,
    l.cliente_id,
    l.vendedor_id,
    v.nome as vendedor_nome,
    l.segmento,
    l.uf,
    l.categoria,
    l.valor_estimado,
    l.score,
    l.status,
    l.status in ('novo', 'qualificado', 'encaminhado', 'em_negociacao') as em_aberto,
    l.criado_em,
    date_trunc('month', l.criado_em)::date as mes,
    l.primeiro_contato_em,
    case when l.primeiro_contato_em is not null
         then round(extract(epoch from (l.primeiro_contato_em - l.criado_em)) / 60.0)::int end
        as minutos_ate_primeiro_contato,
    l.fechado_em
from {{ ref('stg_leads') }} l
left join {{ ref('stg_vendedores') }} v using (vendedor_id)
