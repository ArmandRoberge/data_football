# Recruitment search
Goal: given a team-season and a role, find its weakest areas and rank candidates from other teams who fix them. No new dependency.

## Steps
R1. `team_id` on `player_season_profile` (dbt, not_null test).
R2. `recruit.py`: `team_needs` (team's minutes-weighted mean percentile per metric, role-specific; default needs = 3 weakest, defensive VAEP never a default) and `rank_candidates` (fit = weighted mean percentile on needs; upgrade = fit minus the team's top-3-minutes players in that role; quality = mean over all metrics). Filters: min minutes, age, league/tournament, same season or all provider seasons, exclude own team. Self-check: `uv run python recruit.py`.
R3. `scout.py` page `/recruit` (needs checkboxes, filters, ranked table, CSV export).
R4. This file and the README.

## Status and deviations
- Data is historical (Wyscout 2016-18, StatsBomb 2023-24). Current data was asked for but no free event-level source was verified (only vendor claims of season-total APIs, licence terms unchecked). Plugging in a current source is a separate decision (provider, Amer Sports licence check); a season-totals source would give a reduced metric set (no VAEP/xT/progressive passes).
- No prices, contracts or nationality exist: "best" means fit and quality only. The score is a heuristic on percentiles, not a prediction of transfer success.
- Percentiles are relative to each candidate's own peer group; all-seasons scope mixes leagues of different strength. Never mix providers.
- StatsBomb Bundesliga peer groups are tiny (3-6 players): results there are unreliable.
- Role is derived, so some "MID"/"DEF" candidates are borderline (e.g. a striker listed as MID).
- Goalkeepers are not supported (no GK percentiles).
- Checked by self-check asserts (a top candidate's fit recomputed from SQL), HTTP 200 and a headless-Chrome screenshot; CSV export and the other filters were exercised in Python, not by clicking in a browser.
