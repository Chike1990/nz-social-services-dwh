with snapshot as (
    select * from {{ ref('clients_snapshot') }}
),

ranked as (
    select
        *,
        row_number() over (partition by client_id order by dbt_valid_from asc) as version_rank
    from snapshot
)

select
    {{ dbt_utils.generate_surrogate_key(['client_id', 'dbt_valid_from']) }} as client_key,
    client_id,
    full_name,
    region,
    -- A client's EARLIEST known version has its valid_from pushed back to
    -- "unbounded" (null) rather than left at the date of our first extract.
    -- Without this, any grant approved before the warehouse's first load
    -- would match no history row at all and silently vanish from
    -- fct_benefit_grants's grain. We don't know a client's region before
    -- we started recording it, so the best available assumption is that
    -- their earliest known region also held before that point.
    case when version_rank = 1 then null else dbt_valid_from end as valid_from,
    dbt_valid_to as valid_to,
    dbt_valid_to is null as is_current
from ranked
