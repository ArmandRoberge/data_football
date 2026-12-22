select
    provider,
    game_id,
    competition_id,
    season_id,
    competition_stage,
    game_day,
    cast(game_date as date) as game_date,
    home_team_id,
    away_team_id,
    home_score,
    away_score,
    venue,
    referee
from {{ source('statsbomb', 'games') }}
