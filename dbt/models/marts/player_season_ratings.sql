-- Non-penalty xT and VAEP per 90 for each player in one competition-season, above a minutes threshold
-- (dbt vars min_minutes_league / min_minutes_tournament). VAEP scales differ by provider (10-action horizon):
-- rank within one provider and competition-season only. Defensive VAEP is noisy; treat as indicative.
with games as (
    select provider, game_id, competition_id, season_id from {{ ref('dim_games') }}
),

minutes as (
    select g.provider, g.competition_id, g.season_id, m.player_id, sum(m.minutes_played) as minutes
    from {{ ref('fct_player_minutes') }} m
    join games g using (provider, game_id)
    group by all
),

actions as (
    select
        g.provider, g.competition_id, g.season_id, a.player_id,
        count(*) as actions,
        coalesce(sum(a.xt_value), 0) as xt,
        coalesce(sum(a.vaep_offensive), 0) as vaep_offensive,
        coalesce(sum(a.vaep_defensive), 0) as vaep_defensive,
        coalesce(sum(a.vaep_value), 0) as vaep
    from {{ ref('fct_action_values') }} a
    join games g using (provider, game_id)
    where a.type_name != 'shot_penalty' and a.player_id is not null
    group by all
)

select
    m.provider,
    m.competition_id,
    m.season_id,
    c.competition_name,
    c.season_name,
    c.competition_type,
    m.player_id,
    p.player_name,
    m.minutes,
    a.actions,
    a.xt / m.minutes * 90 as xt_p90,
    a.vaep_offensive / m.minutes * 90 as vaep_offensive_p90,
    a.vaep_defensive / m.minutes * 90 as vaep_defensive_p90,
    a.vaep / m.minutes * 90 as vaep_p90
from minutes m
join actions a using (provider, competition_id, season_id, player_id)
join {{ ref('competitions') }} c using (provider, competition_id, season_id)
join {{ ref('dim_players') }} p using (provider, player_id)
where m.minutes >= case c.competition_type
    when 'league' then {{ var('min_minutes_league') }}
    else {{ var('min_minutes_tournament') }} end
