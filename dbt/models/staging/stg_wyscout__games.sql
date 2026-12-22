select
    provider,
    game_id,
    competition_id,
    season_id,
    cast(null as varchar) as competition_stage,
    game_day,
    cast(game_date as date) as game_date,
    home_team_id,
    away_team_id,
    home_score,
    away_score,
    cast(null as varchar) as venue,
    cast(null as varchar) as referee
from {{ source('wyscout', 'games') }}
