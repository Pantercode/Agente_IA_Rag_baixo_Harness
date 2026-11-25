select
    id as filial_id,
    codigo,
    nome,
    cidade,
    uf,
    regiao,
    telefone,
    email,
    ufs_atendidas::text[] as ufs_atendidas
from {{ source('app', 'filiais') }}
