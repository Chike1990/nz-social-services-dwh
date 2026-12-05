{% snapshot clients_snapshot %}

{{
    config(
        target_schema='snapshots',
        unique_key='client_id',
        strategy='timestamp',
        updated_at='source_updated_at',
    )
}}

select * from {{ source('raw', 'clients') }}

{% endsnapshot %}
