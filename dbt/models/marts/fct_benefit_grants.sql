-- Grain: one row per grant. See docs/metric_contract.md for the full rules
-- this model implements: tie-break on same-day payments, region as of the
-- approval date (not current region), and unpaid grants kept (not dropped).
with grants as (
    select * from {{ ref('stg_grants') }}
),

payments as (
    select * from {{ ref('fct_benefit_payments') }}
),

-- Rank each grant's payments by date, then by payment_id as the tie-break
-- for payments landing on the same day (lowest payment_id wins "first").
ranked_payments as (
    select
        grant_id,
        payment_id,
        payment_date,
        row_number() over (
            partition by grant_id
            order by payment_date asc, payment_id asc
        ) as payment_rank
    from payments
),

first_payment as (
    select grant_id, payment_id as first_payment_id, payment_date as first_payment_date
    from ranked_payments
    where payment_rank = 1
),

-- Left join (not inner): a grant whose approved_date falls outside every
-- dim_client version it has would otherwise silently vanish from the
-- grain. Better to surface that loudly as a failing not_null test
-- (see _marts__facts.yml) than lose a row quietly.
grants_with_region as (
    select
        g.grant_id,
        g.client_id,
        g.benefit_type,
        g.approved_date,
        c.region as region_at_approval
    from grants g
    left join {{ ref('dim_client') }} c
        on g.client_id = c.client_id
       and (c.valid_from is null or g.approved_date >= c.valid_from)
       and (c.valid_to is null or g.approved_date < c.valid_to)
)

select
    gr.grant_id,
    gr.client_id,
    gr.benefit_type,
    gr.region_at_approval,
    gr.approved_date,
    fp.first_payment_id,
    fp.first_payment_date,
    case
        when fp.first_payment_date is not null
        then {{ dbt.datediff('gr.approved_date', 'fp.first_payment_date', 'day') }}
    end as days_to_first_payment,
    fp.first_payment_date is null as is_unpaid
from grants_with_region gr
left join first_payment fp on gr.grant_id = fp.grant_id
