with actions as (
    select
        *,
        lag(type_name) over (partition by provider, game_id order by action_id) as previous_action_type
    from {{ ref('stg_statsbomb__actions') }}
)

select
    a.provider,
    a.game_id,
    a.action_id,
    a.original_event_id as event_id,
    a.team_id,
    a.player_id,
    a.period_id,
    e.minute,
    e.second,
    a.start_x as x,
    a.start_y as y,
    a.bodypart_name,
    a.type_name,
    a.result_name,
    a.result_name = 'success' as is_goal,
    a.type_name = 'shot_penalty' as is_penalty,
    e.statsbomb_xg,
    e.shot_freeze_frame as freeze_frame,
    a.previous_action_type
from actions a
left join {{ ref('stg_statsbomb__events') }} e
    on e.provider = a.provider and e.game_id = a.game_id and e.event_id = a.original_event_id
where a.type_name in ('shot', 'shot_freekick', 'shot_penalty')
  and a.period_id != 5
