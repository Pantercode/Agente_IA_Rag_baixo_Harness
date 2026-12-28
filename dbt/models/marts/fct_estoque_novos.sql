-- Máquinas novas a pronta entrega por modelo x filial.
select
    m.sku,
    m.nome as modelo_nome,
    m.categoria,
    m.preco_novo,
    f.codigo as filial_codigo,
    f.nome as filial_nome,
    f.uf as filial_uf,
    f.ufs_atendidas,
    e.quantidade
from {{ ref('stg_estoque_novos') }} e
join {{ ref('stg_modelos') }} m using (modelo_id)
join {{ ref('stg_filiais') }} f using (filial_id)
