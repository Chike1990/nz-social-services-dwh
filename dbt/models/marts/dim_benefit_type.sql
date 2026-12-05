with distinct_benefit_types as (
    select distinct benefit_type
    from {{ ref('stg_grants') }}
),

surrogate as (
    select
        {{ dbt_utils.generate_surrogate_key(['benefit_type']) }} as benefit_type_key,
        benefit_type
    from distinct_benefit_types
)

select * from surrogate
