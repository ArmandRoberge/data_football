select provider, competition_id, season_id, player_id, metric
from {{ ref('player_season_percentiles') }} group by all having count(*) > 1
