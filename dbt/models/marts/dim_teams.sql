select * from {{ ref('stg_statsbomb__teams') }}
union all by name
select * from {{ ref('stg_wyscout__teams') }}
