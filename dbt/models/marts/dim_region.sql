with distinct_regions as (
    select distinct region
    from {{ ref('stg_clients') }}
),

surrogate as (
    select
        {{ dbt_utils.generate_surrogate_key(['region']) }} as region_key,
        region
    from distinct_regions
)

select * from surrogate
