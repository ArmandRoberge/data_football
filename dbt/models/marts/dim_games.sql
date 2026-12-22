with games as (
    select * from {{ ref('stg_statsbomb__games') }}
    union all by name
    select * from {{ ref('stg_wyscout__games') }}
),

teams as (
    select * from {{ ref('stg_statsbomb__teams') }}
    union all by name
    select * from {{ ref('stg_wyscout__teams') }}
)

select
    g.provider,
    g.game_id,
    g.competition_id,
    g.season_id,
    g.competition_stage,
    g.game_day,
    g.game_date,
    g.home_team_id,
    h.team_name as home_team_name,
    g.away_team_id,
    a.team_name as away_team_name,
    g.home_score,
    g.away_score,
    g.venue,
    g.referee
from games g
left join teams h on h.provider = g.provider and h.team_id = g.home_team_id
left join teams a on a.provider = g.provider and a.team_id = g.away_team_id
