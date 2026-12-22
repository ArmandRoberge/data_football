-- Goal mouth: x = 105, y = 34 +/- 3.66 (SPADL metres, every team attacking left to right).
-- Angle is the angle subtended by the posts. Penalties are excluded from xG.
-- shortcut: Wyscout has no separate 'head' body part ('head/other' covers headers and other body parts),
-- so is_header over-counts there; revisit if the xG model leans on it.
select
    provider,
    game_id,
    action_id,
    sqrt(power(105 - x, 2) + power(34 - y, 2)) as distance,
    atan2(7.32 * (105 - x), power(105 - x, 2) + power(34 - y, 2) - power(3.66, 2)) as angle,
    bodypart_name in ('head', 'head/other') as is_header,
    type_name as shot_type,
    previous_action_type,
    is_goal
from {{ ref('fct_shots') }}
where not is_penalty
