select provider, player_id, max(player_name) as player_name, max(nickname) as nickname
from {{ ref('stg_statsbomb__players') }}
group by provider, player_id
