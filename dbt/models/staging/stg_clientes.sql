select
    id as cliente_id,
    razao_social,
    regexp_replace(cnpj, '\D', '', 'g') as cnpj,
    segmento,
    porte,
    cidade,
    uf,
    vendedor_id,
    criado_em
from {{ source('app', 'clientes') }}
