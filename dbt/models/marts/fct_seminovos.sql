select
    fr.frota_id,
    fr.numero_serie,
    m.sku,
    m.nome as modelo_nome,
    m.categoria,
    m.energia,
    fr.ano,
    fr.horimetro,
    fr.preco_venda,
    f.codigo as filial_codigo,
    f.cidade as filial_cidade,
    f.uf as filial_uf
from {{ ref('stg_frota') }} fr
join {{ ref('stg_modelos') }} m using (modelo_id)
join {{ ref('stg_filiais') }} f on f.filial_id = fr.filial_id
where fr.status = 'a_venda'
