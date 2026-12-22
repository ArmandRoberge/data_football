select * from {{ ref('fct_player_minutes') }} where minutes_played not between 0 and 130
