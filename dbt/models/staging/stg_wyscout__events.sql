-- minute is the match clock (period 2 starts at 45, extra time at 90/105), like StatsBomb's
select
    provider,
    game_id,
    cast(event_id as varchar) as event_id,
    period_id,
    cast(floor(milliseconds / 60000) as bigint) + case period_id when 2 then 45 when 3 then 90 when 4 then 105 else 0 end as minute,
    cast(floor(milliseconds / 1000) as bigint) % 60 as second,
    team_id,
    player_id,
    type_name
from {{ source('wyscout', 'events') }}
