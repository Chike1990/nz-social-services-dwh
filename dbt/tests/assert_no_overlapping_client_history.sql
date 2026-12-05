-- A client must never have two SCD2 versions whose [valid_from, valid_to)
-- ranges overlap. This test fails (returns rows) if that ever happens.
select
    a.client_id,
    a.valid_from as a_valid_from,
    a.valid_to as a_valid_to,
    b.valid_from as b_valid_from,
    b.valid_to as b_valid_to
from {{ ref('dim_client') }} a
join {{ ref('dim_client') }} b
    on a.client_id = b.client_id
    and a.client_key != b.client_key
    and a.valid_from < coalesce(b.valid_to, timestamp '9999-12-31')
    and b.valid_from < coalesce(a.valid_to, timestamp '9999-12-31')
