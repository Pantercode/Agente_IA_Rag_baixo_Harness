select
    id as contrato_id,
    cliente_id,
    vendedor_id,
    filial_id,
    tipo,
    status,
    inicio,
    fim,
    (fim - inicio + 1) as dias,
    valor_total::double as valor_total,
    date_trunc('month', inicio)::date as mes,
    criado_em
from {{ source('app', 'contratos') }}
