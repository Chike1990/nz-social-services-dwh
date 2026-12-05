with source as (
    select * from {{ source('raw', 'payments') }}
),

-- The raw extract can contain the same payment loaded twice (same
-- payment_id, identical row) from a re-run or duplicate file. Collapse to
-- one row per payment_id here, once, so every downstream model only ever
-- sees a payment once.
deduplicated as (
    select *
    from source
    qualify row_number() over (partition by payment_id order by payment_id) = 1
),

cleaned as (
    select
        payment_id,
        grant_id,
        cast(amount_cents as bigint) as amount_cents,
        cast(payment_date as date) as payment_date
    from deduplicated
)

select * from cleaned
