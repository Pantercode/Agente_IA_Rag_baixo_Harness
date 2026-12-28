-- Receita por mês x filial x vendedor x categoria (reconhecida no mês de início do contrato).
select
    c.mes,
    c.filial_id,
    f.codigo as filial_codigo,
    c.vendedor_id,
    v.nome as vendedor_nome,
    c.tipo,
    coalesce(m.categoria, 'treinamento') as categoria,
    count(distinct c.contrato_id) as contratos,
    sum(i.quantidade) as unidades,
    round(sum(i.valor_item)::numeric, 2)::double as receita
from {{ ref('stg_contratos') }} c
join {{ ref('stg_itens_contrato') }} i using (contrato_id)
left join {{ ref('stg_modelos') }} m using (modelo_id)
join {{ ref('stg_filiais') }} f on f.filial_id = c.filial_id
join {{ ref('stg_vendedores') }} v on v.vendedor_id = c.vendedor_id
where c.status in ('ativo', 'encerrado')
group by 1, 2, 3, 4, 5, 6, 7
