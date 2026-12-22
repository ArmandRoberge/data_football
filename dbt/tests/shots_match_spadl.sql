-- fct_shots must equal the SPADL shot actions outside period 5
select * from (
    select
        (select count(*) from {{ ref('fct_shots') }}) as shots,
        (select count(*) from {{ ref('fct_actions') }}
          where type_name in ('shot', 'shot_freekick', 'shot_penalty') and period_id != 5) as spadl_shots
) where shots != spadl_shots
