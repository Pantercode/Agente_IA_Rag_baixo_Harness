select
    id as frota_id,
    numero_serie,
    modelo_id,
    filial_id,
    ano,
    horimetro,
    status,
    preco_venda::double as preco_venda
from {{ source('app', 'frota') }}
