-- one feature row per non-penalty shot; distance and angle in range
select 'count' as problem from (
    select (select count(*) from {{ ref('fct_shot_features') }}) as n,
           (select count(*) from {{ ref('fct_shots') }} where not is_penalty) as expected
) where n != expected
union all
select 'range' from {{ ref('fct_shot_features') }}
where distance not between 0 and 130 or angle not between 0 and pi()
