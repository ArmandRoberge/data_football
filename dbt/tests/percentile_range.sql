select * from {{ ref('player_season_percentiles') }} where percentile < 0 or percentile > 100
