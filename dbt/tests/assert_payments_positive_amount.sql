-- Business rule: a payment amount must be above zero. Fails (returns rows)
-- if any payment is zero or negative.
select payment_id, amount_cents
from {{ ref('fct_benefit_payments') }}
where amount_cents <= 0
