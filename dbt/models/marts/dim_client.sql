with snapshot as (
    select * from {{ ref('clients_snapshot') }}
)

select
    {{ dbt_utils.generate_surrogate_key(['client_id', 'dbt_valid_from']) }} as client_key,
    client_id,
    full_name,
    region,
    dbt_valid_from as valid_from,
    dbt_valid_to as valid_to,
    dbt_valid_to is null as is_current
from snapshot
