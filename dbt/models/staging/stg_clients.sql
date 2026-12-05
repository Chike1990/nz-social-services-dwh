with source as (
    select * from {{ source('raw', 'clients') }}
),

cleaned as (
    select
        client_id,
        trim(full_name) as full_name,
        trim(region) as region,
        source_updated_at
    from source
)

select * from cleaned
