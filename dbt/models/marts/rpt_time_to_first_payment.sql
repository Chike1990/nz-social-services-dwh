-- The business deliverable: answers docs/metric_contract.md's question
-- directly. One row per grouping level (overall, by benefit type, by
-- region-at-approval), each showing volume, median wait, and unpaid
-- grants kept separate from the median — never folded into it.
--
-- CASE WHEN inside the aggregate, not FILTER (WHERE ...): FILTER isn't
-- supported in Snowflake's SQL dialect, so this stays portable across
-- both targets without a warehouse-specific branch. MEDIAN() itself is a
-- native aggregate on both DuckDB and Snowflake — no portability problem
-- there.
with grants as (
    select * from {{ ref('fct_benefit_grants') }}
),

overall as (
    select
        'overall' as grouping_level,
        'All' as group_value,
        count(case when not is_unpaid then 1 end) as paid_grants,
        count(case when is_unpaid then 1 end) as unpaid_grants,
        median(case when not is_unpaid then days_to_first_payment end) as median_days_to_first_payment
    from grants
),

by_benefit_type as (
    select
        'benefit_type' as grouping_level,
        benefit_type as group_value,
        count(case when not is_unpaid then 1 end) as paid_grants,
        count(case when is_unpaid then 1 end) as unpaid_grants,
        median(case when not is_unpaid then days_to_first_payment end) as median_days_to_first_payment
    from grants
    group by benefit_type
),

by_region as (
    select
        'region_at_approval' as grouping_level,
        region_at_approval as group_value,
        count(case when not is_unpaid then 1 end) as paid_grants,
        count(case when is_unpaid then 1 end) as unpaid_grants,
        median(case when not is_unpaid then days_to_first_payment end) as median_days_to_first_payment
    from grants
    group by region_at_approval
)

select * from overall
union all
select * from by_benefit_type
union all
select * from by_region
order by grouping_level, group_value
