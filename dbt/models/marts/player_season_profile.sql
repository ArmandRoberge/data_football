-- One row per player and competition-season (players above the minutes threshold, see player_season_ratings):
-- non-penalty per-90 scouting metrics, a derived role, main team and age. Peer group for percentiles = provider + competition-season + role.
-- role is derived from where the player acts, not an official position: GK (keeper actions), DEF (deep, or wide and defensively active:
-- full-backs), FWD (high average position), otherwise MID. Crude by design: wide midfielders and wing-backs can land in either group.
-- Key pass = successful pass/cross directly before a teammate's shot; assist = key pass before a goal (penalties excluded).
-- Progressive pass = successful pass/cross ending at least 25% closer to the goal centre than it started.
-- VAEP is provider-scaled: never compare across providers. xg_model / xt / vaep columns are null-filled to 0 until train_*.py has run (two dbt builds).
with acts as (
    select
        provider, game_id, action_id, team_id, player_id, type_name, result_name, start_x, start_y, end_x, end_y,
        lag(type_name) over w as prev_type,
        lag(result_name) over w as prev_result,
        lag(team_id) over w as prev_team,
        lag(player_id) over w as prev_player
    from {{ ref('fct_actions') }}
    window w as (partition by provider, game_id order by action_id)
),

games as (
    select provider, game_id, competition_id, season_id, game_date from {{ ref('dim_games') }}
),

season_end as (
    select provider, competition_id, season_id, max(game_date) as season_end from games group by all
),

player_acts as (
    select
        g.provider, g.competition_id, g.season_id, a.player_id,
        count(*) as n_actions,
        avg(a.start_x) as mean_x,
        avg(abs(a.start_y - 34)) as wide,
        count(*) filter (where a.type_name in ('tackle', 'interception', 'clearance'))::double / count(*) as def_share,
        count(*) filter (where a.type_name like 'keeper%' or a.type_name = 'goalkick')::double / count(*) as gk_share,
        count(*) filter (where a.type_name in ('shot', 'shot_freekick')) as shots,
        count(*) filter (where a.type_name in ('shot', 'shot_freekick') and a.result_name = 'success') as goals,
        count(*) filter (where a.type_name in ('pass', 'cross')) as passes,
        count(*) filter (where a.type_name in ('pass', 'cross') and a.result_name = 'success') as passes_ok,
        count(*) filter (
            where a.type_name in ('pass', 'cross') and a.result_name = 'success'
              and sqrt(power(105 - a.end_x, 2) + power(34 - a.end_y, 2)) <= 0.75 * sqrt(power(105 - a.start_x, 2) + power(34 - a.start_y, 2))
        ) as progressive_passes,
        count(*) filter (where a.type_name = 'take_on' and a.result_name = 'success') as take_ons_won,
        count(*) filter (where a.type_name = 'tackle') as tackles,
        count(*) filter (where a.type_name = 'interception') as interceptions,
        count(*) filter (where a.type_name = 'clearance') as clearances
    from acts a join games g using (provider, game_id)
    where a.player_id is not null
    group by all
),

creation as (
    select
        g.provider, g.competition_id, g.season_id, a.prev_player as player_id,
        count(*) as key_passes,
        count(*) filter (where a.result_name = 'success') as assists
    from acts a join games g using (provider, game_id)
    where a.type_name in ('shot', 'shot_freekick') and a.prev_type in ('pass', 'cross') and a.prev_result = 'success'
      and a.prev_team = a.team_id and a.prev_player is not null
    group by all
),

xg as (
    select g.provider, g.competition_id, g.season_id, s.player_id, coalesce(sum(s.xg_model), 0) as xg
    from {{ ref('fct_shots') }} s join games g using (provider, game_id)
    where not s.is_penalty
    group by all
),

team_minutes as (
    select provider, competition_id, season_id, player_id, team_id
    from (
        select g.provider, g.competition_id, g.season_id, m.player_id, m.team_id, sum(m.minutes_played) as mins
        from {{ ref('fct_player_minutes') }} m join games g using (provider, game_id)
        group by all
    )
    qualify row_number() over (partition by provider, competition_id, season_id, player_id order by mins desc nulls last) = 1
),

base as (
    select
        r.provider, r.competition_id, r.season_id, r.competition_name, r.season_name, r.competition_type,
        r.player_id, r.player_name, p.display_name, tm.team_id, t.team_name,
        floor(date_diff('day', p.birth_date, e.season_end) / 365.25)::int as age,
        r.minutes, pa.n_actions,
        case
            when pa.gk_share >= 0.05 then 'GK'
            when pa.mean_x < 48 or (pa.wide >= 22 and pa.mean_x < 62 and pa.def_share >= 0.04) then 'DEF'
            when pa.mean_x >= 66 then 'FWD'
            else 'MID'
        end as role,
        pa.goals, coalesce(c.assists, 0) as assists, coalesce(x.xg, 0) as xg, pa.shots,
        pa.goals / r.minutes * 90 as goals_p90,
        pa.shots / r.minutes * 90 as shots_p90,
        coalesce(x.xg, 0) / r.minutes * 90 as xg_p90,
        coalesce(x.xg, 0) / nullif(pa.shots, 0) as xg_per_shot,
        r.xt_p90,
        r.vaep_offensive_p90,
        pa.passes / r.minutes * 90 as passes_p90,
        pa.passes_ok::double / nullif(pa.passes, 0) as pass_completion,
        coalesce(c.key_passes, 0) / r.minutes * 90 as key_passes_p90,
        coalesce(c.assists, 0) / r.minutes * 90 as assists_p90,
        pa.progressive_passes / r.minutes * 90 as progressive_passes_p90,
        pa.take_ons_won / r.minutes * 90 as take_ons_won_p90,
        pa.tackles / r.minutes * 90 as tackles_p90,
        pa.interceptions / r.minutes * 90 as interceptions_p90,
        pa.clearances / r.minutes * 90 as clearances_p90,
        r.vaep_defensive_p90,
        r.vaep_p90
    from {{ ref('player_season_ratings') }} r
    join player_acts pa using (provider, competition_id, season_id, player_id)
    left join creation c using (provider, competition_id, season_id, player_id)
    left join xg x using (provider, competition_id, season_id, player_id)
    left join team_minutes tm using (provider, competition_id, season_id, player_id)
    left join {{ ref('dim_teams') }} t on t.provider = tm.provider and t.team_id = tm.team_id
    left join {{ ref('dim_players') }} p using (provider, player_id)
    left join season_end e using (provider, competition_id, season_id)
)

select * from base
