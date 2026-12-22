select
    provider,
    game_id,
    event_id,
    period_id,
    index as event_index,
    minute,
    second,
    team_id,
    cast(player_id as bigint) as player_id,
    type_name,
    cast(json_extract(extra, '$.substitution.replacement.id') as bigint) as substitute_player_id,
    coalesce(
        json_extract_string(extra, '$.foul_committed.card.name'),
        json_extract_string(extra, '$.bad_behaviour.card.name')
    ) as card_name,
    cast(json_extract(extra, '$.shot.statsbomb_xg') as double) as statsbomb_xg,
    json_extract_string(extra, '$.shot.technique.name') as technique,
    cast(json_extract(extra, '$.shot.freeze_frame') as varchar) as shot_freeze_frame,
    freeze_frame_360
from {{ source('statsbomb', 'events') }}
