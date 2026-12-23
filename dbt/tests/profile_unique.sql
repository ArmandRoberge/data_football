select provider, competition_id, season_id, player_id
from {{ ref('player_season_profile') }}
group by all having count(*) > 1
