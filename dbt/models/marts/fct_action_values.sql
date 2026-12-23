-- xt_value / vaep_value come from train_xt.py and train_vaep.py (they read fct_actions), so like
-- fct_shots.xg_model a fresh clone needs two dbt builds: the first leaves them null, the second fills them.
-- VAEP excludes period 5, so those actions have null VAEP columns. VAEP scales differ by provider
-- (its 10-action horizon spans less game time in StatsBomb): compare players within one provider only.
{% set has_files = execute and run_query("select count(*) from glob('../data/models/xt.parquet') g join glob('../data/models/vaep.parquet') h on true").columns[0][0] > 0 %}

select
    a.provider,
    a.game_id,
    a.action_id,
    a.team_id,
    a.player_id,
    a.type_name,
    a.result_name,
{% if has_files %}
    t.xt_value,
    v.p_scores,
    v.p_concedes,
    v.offensive_value as vaep_offensive,
    v.defensive_value as vaep_defensive,
    v.vaep_value
from {{ ref('fct_actions') }} a
left join {{ source('models', 'xt') }} t using (provider, game_id, action_id)
left join {{ source('models', 'vaep') }} v using (provider, game_id, action_id)
{% else %}
    cast(null as double) as xt_value,
    cast(null as double) as p_scores,
    cast(null as double) as p_concedes,
    cast(null as double) as vaep_offensive,
    cast(null as double) as vaep_defensive,
    cast(null as double) as vaep_value
from {{ ref('fct_actions') }} a
{% endif %}
