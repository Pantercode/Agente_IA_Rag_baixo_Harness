-- Visão mínima do cliente para o agente (sem CNPJ/contatos: minimização de dados - LGPD).
select
    cliente_id,
    razao_social,
    segmento,
    porte,
    cidade,
    uf,
    vendedor_id
from {{ ref('stg_clientes') }}
