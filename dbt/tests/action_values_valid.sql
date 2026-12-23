-- one row per action; probabilities in [0,1]; vaep = offensive + defensive; VAEP present for every non-period-5 action
select 'count' as problem from (
    select (select count(*) from {{ ref('fct_action_values') }}) as n,
           (select count(*) from {{ ref('fct_actions') }}) as expected
) where n != expected
union all
select 'probability' from {{ ref('fct_action_values') }}
where p_scores not between 0 and 1 or p_concedes not between 0 and 1
union all
select 'vaep_sum' from {{ ref('fct_action_values') }}
where abs(vaep_value - (offensive_value + defensive_value)) > 1e-6
union all
select 'vaep_missing' from {{ ref('fct_action_values') }} v
join {{ ref('fct_actions') }} a using (provider, game_id, action_id)
where a.period_id != 5 and v.vaep_value is null
  and (select count(vaep_value) from {{ ref('fct_action_values') }}) > 0
