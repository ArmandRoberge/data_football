select 'fct_shots' as model, game_id, action_id from {{ ref('fct_shots') }}
where x not between 0 and 105 or y not between 0 and 68
union all
select 'fct_actions', game_id, action_id from {{ ref('fct_actions') }}
where start_x not between 0 and 105 or end_x not between 0 and 105
   or start_y not between 0 and 68 or end_y not between 0 and 68
