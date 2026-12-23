{{ config(severity='warn') }}
-- peer groups under 10 players make percentiles unreliable
select distinct provider, competition_id, season_id, role, peer_count
from {{ ref('player_season_percentiles') }} where peer_count < 10
