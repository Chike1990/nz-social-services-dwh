with source as (
    select * from {{ source('raw', 'case_contacts') }}
),

cleaned as (
    select
        contact_id,
        client_id,
        cast(contact_date as date) as contact_date,
        trim(contact_type) as contact_type,
        trim(channel) as channel
    from source
)

select * from cleaned
