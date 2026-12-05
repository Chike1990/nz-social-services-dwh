-- Business rule: a grant cannot be paid before it was approved. Fails
-- (returns rows) if any payment predates its own grant's approved_date.
select p.payment_id, p.grant_id, p.payment_date, g.approved_date
from {{ ref('fct_benefit_payments') }} p
join {{ ref('stg_grants') }} g on p.grant_id = g.grant_id
where p.payment_date < g.approved_date
