-- Grain: one row per distinct payment. Deduplication already happened in
-- stg_payments (see Milestone 2) — this model does not need to repeat it,
-- and deliberately doesn't, so there is exactly one place dedup logic lives.
select
    payment_id,
    grant_id,
    amount_cents,
    payment_date
from {{ ref('stg_payments') }}
