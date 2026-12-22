-- when predictions exist: probabilities in [0,1], and every non-penalty shot has one
select * from {{ ref('fct_shots') }}
where xg_model not between 0 and 1
   or (not is_penalty and xg_model is null and (select count(xg_model) from {{ ref('fct_shots') }}) > 0)
