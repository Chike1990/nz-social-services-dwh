-- assert_no_overlapping_client_history only checks that versions don't
-- overlap EACH OTHER — it says nothing about whether the dates themselves
-- are plausible. A real bug (write_pandas silently serializing a
-- timestamp as garbage ~56 million AD instead of raising a cast error)
-- passed that test cleanly, because a garbage-but-internally-consistent
-- boundary doesn't overlap anything. This test catches that class of bug
-- directly: every non-null history boundary must fall within a sane
-- window for this project's data.
select client_id, valid_from, valid_to
from {{ ref('dim_client') }}
where (valid_from is not null and (valid_from < date '2020-01-01' or valid_from > date '2035-01-01'))
   or (valid_to is not null and (valid_to < date '2020-01-01' or valid_to > date '2035-01-01'))
