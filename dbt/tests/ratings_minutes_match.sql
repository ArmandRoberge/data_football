-- minutes in the ratings equal the summed fct_player_minutes for the same player and competition-season
select r.provider, r.competition_id, r.season_id, r.player_id, r.minutes, m.minutes as expected
from {{ ref('player_season_ratings') }} r
join (
    select g.provider, g.competition_id, g.season_id, p.player_id, sum(p.minutes_played) as minutes
    from {{ ref('fct_player_minutes') }} p join {{ ref('dim_games') }} g using (provider, game_id)
    group by all
) m using (provider, competition_id, season_id, player_id)
where r.minutes != m.minutes
