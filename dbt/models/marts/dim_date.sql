-- A plain DuckDB date spine (generate_series) rather than dbt_utils.date_spine.
-- dbt_utils.date_spine translates to each warehouse's own date arithmetic,
-- which is extra indirection for something this simple. When this project
-- moves to Snowflake, this model can either stay as-is with Snowflake's own
-- GENERATE_SERIES-equivalent, or switch to dbt_utils.date_spine — both are
-- one-line changes, not a redesign.
with days as (
    select unnest(generate_series(date '2025-01-01', date '2027-12-31', interval 1 day)) as date_day
)

select
    cast(strftime(date_day, '%Y%m%d') as integer) as date_key,
    date_day,
    extract(year from date_day) as year,
    extract(month from date_day) as month,
    extract(day from date_day) as day,
    extract(quarter from date_day) as quarter,
    extract(dow from date_day) as day_of_week,
    strftime(date_day, '%A') as day_name,
    strftime(date_day, '%B') as month_name
from days
