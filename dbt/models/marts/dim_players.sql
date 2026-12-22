select provider, player_id, max(player_name) as player_name, max(nickname) as nickname
from (
    select * from {{ ref('stg_statsbomb__players') }}
    union all by name
    select * from {{ ref('stg_wyscout__players') }}
)
group by provider, player_id
