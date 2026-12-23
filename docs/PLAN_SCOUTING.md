# Scouting tool
Goal: a reporting tool for player scouting (inspired by FBref scouting reports / StatsBomb IQ profiles). New dependency allowed: nicegui. Nothing else without asking.
Out of scope for now: team and match pages, shortlists.

## Steps
S1. dbt `player_season_profile`: per-90 metrics, derived role (GK/DEF/MID/FWD from action positions), main team, age (Wyscout only).
S2. dbt `player_season_percentiles`: long format, `percent_rank` within provider + competition-season + role; GK excluded.
S3. plots.py `pizza`, `compare_chart`; report.py `player_report` (one A4 page, PNG + PDF).
S4. report.py `similar_players`: cosine on z-scored per-90 vectors, same provider and role.
S5. scout.py (NiceGUI): search, player profile, compare, PDF download.
S6. Remove the Streamlit app and dependency; README.

## Status and deviations
- S1: birth_date added to stg_wyscout__players / dim_players. Role rule: GK if keeper actions >= 5% of actions; DEF if mean x < 48 or (wide and mean x < 62 and defensive share >= 4%); FWD if mean x >= 66; else MID. Key passes/assists = successful pass or cross directly before a teammate's shot. Role thresholds were calibrated on a few known players only.
- S2: 3 StatsBomb Bundesliga peer groups have < 10 players (warn test `percentile_peer_group`); percentiles there are unreliable. `xg_per_shot` is 0 for players without shots.
- S3: the radar was replaced by a dumbbell chart (`compare_chart`): 16 metrics were unreadable on a radar.
- S3: Wyscout team names had literal `\uXXXX` escapes; decoded in `ingest.py` (`unescape_names`) and the existing teams Parquet patched in place.
- S5: UI reworked after a first look (search-first home, role badges, VAEP bars, 2x2 profile grid, similar-players list); checked by headless Chrome screenshots and HTTP status, not by hand in a browser.
- S6: Streamlit removed. dbt Charts board unchanged.
- UI redesign: custom design system (light/dark, `?dark=1` flag), AG Grid tables, ECharts pizza/dumbbell/needs charts, transparent SVG pitches, tabs on the profile, `display_name` (Wyscout nickname, else full name) as short player name. Team and competition names unchanged. Committed as one step for U2-U4. Checked by headless-Chrome screenshots (light, dark, GK, StatsBomb) and HTTP status; hover/animation not tested.
- Fixed a crash for players without age (StatsBomb) in `report.header`.
