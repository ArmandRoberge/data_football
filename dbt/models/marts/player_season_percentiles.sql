-- Long format: one row per player-season x metric. Percentile (0-100) within provider + competition-season + role.
-- GK excluded in v1. xg_per_shot is 0 for players without shots.
with long as (
    unpivot (
        select provider, competition_id, season_id, player_id, role,
            goals_p90, shots_p90, xg_p90, coalesce(xg_per_shot, 0) as xg_per_shot, xt_p90, vaep_offensive_p90,
            passes_p90, pass_completion, key_passes_p90, assists_p90, progressive_passes_p90, take_ons_won_p90,
            tackles_p90, interceptions_p90, clearances_p90, vaep_defensive_p90
        from {{ ref('player_season_profile') }} where role != 'GK'
    )
    on columns(* exclude (provider, competition_id, season_id, player_id, role))
    into name metric value value
)

select
    provider, competition_id, season_id, player_id, role, metric,
    case
        when metric in ('goals_p90', 'shots_p90', 'xg_p90', 'xg_per_shot', 'xt_p90', 'vaep_offensive_p90') then 'Attacking'
        when metric in ('passes_p90', 'pass_completion', 'key_passes_p90', 'assists_p90', 'progressive_passes_p90', 'take_ons_won_p90') then 'Possession'
        else 'Defending' end as metric_group,
    value,
    100 * percent_rank() over (partition by provider, competition_id, season_id, role, metric order by value) as percentile,
    count(*) over (partition by provider, competition_id, season_id, role, metric) as peer_count
from long
