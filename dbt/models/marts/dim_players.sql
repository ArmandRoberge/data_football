select provider, player_id, max(player_name) as player_name, max(nickname) as nickname, max(birth_date) as birth_date,
    coalesce(max(nickname), max(player_name)) as display_name  -- short name for the UI
from (
    select * from {{ ref('stg_statsbomb__players') }}
    union all by name
    select * from {{ ref('stg_wyscout__players') }}
)
group by provider, player_id
