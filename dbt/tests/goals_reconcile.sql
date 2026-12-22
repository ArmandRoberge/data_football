-- Wyscout games 2499781, 2565863, 2576063, 2576181 are excluded: one goal each is missing from the source events.
-- goals per game/team = own successful shots + opponent own-goal results = official score
with official as (
    select provider, game_id, home_team_id as team_id, home_score as score from {{ ref('dim_games') }}
    union all
    select provider, game_id, away_team_id, away_score from {{ ref('dim_games') }}
),
shot_goals as (
    select provider, game_id, team_id, count(*) as n from {{ ref('fct_shots') }} where is_goal group by all
),
own_goals as (
    select a.provider, a.game_id, o.team_id, count(*) as n
    from {{ ref('fct_actions') }} a
    join official o on o.provider = a.provider and o.game_id = a.game_id and o.team_id != a.team_id
    where a.result_name = 'owngoal' and a.period_id != 5
    group by all
)
select o.provider, o.game_id, o.team_id, o.score, coalesce(s.n, 0) as shot_goals, coalesce(g.n, 0) as own_goals
from official o
left join shot_goals s using (provider, game_id, team_id)
left join own_goals g using (provider, game_id, team_id)
where o.score != coalesce(s.n, 0) + coalesce(g.n, 0)
  and not (o.provider = 'wyscout' and o.game_id in (2499781, 2565863, 2576063, 2576181))
