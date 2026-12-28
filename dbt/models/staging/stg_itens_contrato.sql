select
    id as item_id,
    contrato_id,
    modelo_id,
    frota_id,
    descricao,
    quantidade,
    periodo,
    valor_unitario::double as valor_unitario,
    (valor_unitario * quantidade)::double as valor_item
from {{ source('app', 'itens_contrato') }}
