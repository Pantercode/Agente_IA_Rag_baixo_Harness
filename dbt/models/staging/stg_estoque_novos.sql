select modelo_id, filial_id, quantidade
from {{ source('app', 'estoque_novos') }}
where quantidade > 0
