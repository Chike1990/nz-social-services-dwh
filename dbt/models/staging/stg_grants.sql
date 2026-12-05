with source as (
    select * from {{ source('raw', 'grants') }}
),

cleaned as (
    select
        grant_id,
        client_id,
        trim(benefit_type) as benefit_type,
        cast(approved_date as date) as approved_date
    from source
)

select * from cleaned
