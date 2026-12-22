select * from {{ ref('stg_statsbomb__actions') }}
union all by name
select * from {{ ref('stg_wyscout__actions') }}
