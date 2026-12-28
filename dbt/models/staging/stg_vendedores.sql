select
    id as vendedor_id,
    nome,
    lower(email) as email,
    telefone,
    filial_id,
    ufs as ufs,
    segmentos,
    especialidades,
    nivel,
    capacidade_dia,
    meta_mensal::double as meta_mensal,
    ativo
from {{ source('app', 'vendedores') }}
