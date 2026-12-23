select
    provider,
    game_id,
    team_id,
    player_id,
    player_name,
    nickname,
    jersey_number,
    is_starter,
    cast(null as bigint) as starting_position_id,
    cast(null as varchar) as starting_position_name,
    minutes_played,
    cast(birth_date as date) as birth_date
from {{ source('wyscout', 'players') }}
