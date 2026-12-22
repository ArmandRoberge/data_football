-- composite (provider, id) keys; generic unique tests are single-column only
select 'dim_games' as model, provider, game_id::varchar as id from {{ ref('dim_games') }} group by 2, 3 having count(*) > 1
union all select 'dim_teams', provider, team_id::varchar from {{ ref('dim_teams') }} group by 2, 3 having count(*) > 1
union all select 'dim_players', provider, player_id::varchar from {{ ref('dim_players') }} group by 2, 3 having count(*) > 1
union all select 'fct_player_minutes', provider, game_id || '-' || player_id from {{ ref('fct_player_minutes') }} group by 2, 3 having count(*) > 1
union all select 'fct_actions', provider, game_id || '-' || action_id from {{ ref('fct_actions') }} group by 2, 3 having count(*) > 1
union all select 'fct_shots', provider, game_id || '-' || action_id from {{ ref('fct_shots') }} group by 2, 3 having count(*) > 1
