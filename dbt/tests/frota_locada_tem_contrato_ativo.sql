-- Toda unidade "locado" precisa estar em um contrato ativo (consistência frota x contratos).
select f.frota_id
from {{ ref('stg_frota') }} f
where f.status = 'locado'
  and not exists (
      select 1
      from {{ ref('stg_itens_contrato') }} i
      join {{ ref('stg_contratos') }} c using (contrato_id)
      where i.frota_id = f.frota_id and c.status = 'ativo'
  )
