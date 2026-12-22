-- socceraction's minutes_played double-counts first-half stoppage time (its period durations are
-- measured from nominal period starts), so minutes are recomputed from the event clock here.
with game_end as (
    select provider, game_id, max(minute) as end_minute
    from {{ ref('stg_statsbomb__events') }}
    where type_name = 'Half End' and period_id <= 4
    group by all
),

subbed_off as (
    select provider, game_id, player_id, min(minute) as minute
    from {{ ref('stg_statsbomb__events') }}
    where type_name = 'Substitution' or card_name in ('Second Yellow', 'Red Card')
    group by all
),

subbed_on as (
    select provider, game_id, substitute_player_id as player_id, min(minute) as minute
    from {{ ref('stg_statsbomb__events') }}
    where type_name = 'Substitution'
    group by all
),

statsbomb as (
    select
        p.provider,
        p.game_id,
        p.team_id,
        p.player_id,
        p.player_name,
        p.nickname,
        p.jersey_number,
        p.is_starter,
        p.starting_position_id,
        p.starting_position_name,
        least(coalesce(off.minute, e.end_minute), e.end_minute) - coalesce(on_.minute, 0) as minutes_played
    from {{ ref('stg_statsbomb__players') }} p
    join game_end e using (provider, game_id)
    left join subbed_off off using (provider, game_id, player_id)
    left join subbed_on on_ using (provider, game_id, player_id)
)

select * from statsbomb
union all by name
-- Wyscout minutes come from socceraction's loader; they are wrong for the extra-time games
-- (inflated to ~132) and a few substitutes get negative values, so out-of-range values become null.
select
    provider, game_id, team_id, player_id, player_name, nickname, jersey_number, is_starter,
    starting_position_id, starting_position_name,
    case when minutes_played between 0 and 130 then minutes_played end as minutes_played
from {{ ref('stg_wyscout__players') }}
