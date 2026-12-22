select provider, team_id, team_name
from {{ source('wyscout', 'teams') }}
