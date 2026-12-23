-- no player under the minutes threshold of their competition type
select * from {{ ref('player_season_ratings') }}
where minutes < case competition_type
    when 'league' then {{ var('min_minutes_league') }}
    else {{ var('min_minutes_tournament') }} end
