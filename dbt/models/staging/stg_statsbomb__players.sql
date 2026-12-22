select
    provider,
    game_id,
    team_id,
    player_id,
    player_name,
    nickname,
    jersey_number,
    is_starter,
    starting_position_id,
    starting_position_name,
    minutes_played
from {{ source('statsbomb', 'players') }}
