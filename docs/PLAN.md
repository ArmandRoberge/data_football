# Phase A: thin, reproducible base
StatsBomb open data -> Parquet -> DuckDB, modelled with dbt into clean action and shot tables.
Foundation for xG/action value (B-C), tactical (D), semantic layer + agent (E).

## Done when
- `uv run python ingest.py && cd dbt && uv run dbt build --profiles-dir .` rebuilds from an empty data/ folder
- All dbt tests pass, incl. goals reconciliation
- One SQL query returns every shot with context (provider, game, team, player, minute, x/y, body part,
  previous action, statsbomb_xg)
- README explains setup and data licence in under one screen

## Non-negotiable
- `provider` column on every table
- Raw events stored next to SPADL (SPADL drops StatsBomb xG and 360 frames)
- Goals reconciliation test; correct minutes played; no data committed

## Layout
pyproject.toml, uv.lock, README.md, .gitignore, ingest.py, config.yml,
dbt/{dbt_project.yml, profiles.yml, models/sources.yml, models/staging/, models/marts/, tests/}, data/ (ignored)

## Steps (each Check must pass before the next)
1. Env: uv init (Python version supported by socceraction's current PyPI classifiers);
   deps socceraction, pandas, pyarrow, pyyaml, dbt-core, dbt-duckdb.
   Check: `uv run dbt --version` lists duckdb adapter; `git status` shows no data files.
2. Licence: read StatsBomb open-data terms, add Data section + attribution to README.
   Check: README has source, licence link, attribution.
3. config.yml: Euro 2024 + Bundesliga 2023/24 (competition 9, season 281); look up Euro 2024 ids in competitions.json.
   Check: dry run lists 85 games (51 + 34).
4. ingest.py: socceraction StatsBombLoader -> games, teams, players (minutes_played), events (load_360=True),
   SPADL via spadl.statsbomb.convert_to_actions(events, home_team_id). Add provider='statsbomb'.
   Serialise nested columns to JSON strings. One Parquet per entity in data/raw/statsbomb/, overwrite on rerun.
   Check: row counts printed; second run gives identical files.
5. dbt project: profiles.yml -> ../football.duckdb; sources.yml meta.external_location "../data/raw/statsbomb/{name}.parquet".
   Check: dbt debug passes; count(*) works per source.
6. Staging: one stg_statsbomb__<entity> each; rename, cast, parse needed JSON only. Check: dbt build -s staging green.
7. Marts: dim_games, dim_teams, dim_players, fct_player_minutes, fct_actions, fct_shots
   (keys (provider, id); fct_shots excludes period 5, has is_goal, is_penalty, statsbomb_xg, freeze_frame JSON,
   previous_action_type, x/y from SPADL via original_event_id). Check: the Done-when shot query works.
8. Tests: unique/not_null keys; relationships to dim_games/dim_players; accepted_values on SPADL type/result names.
   Singular: goals per game/team = own successful shots + opponent 'owngoal' results = official score;
   fct_shots count = SPADL shot/shot_freekick/shot_penalty outside period 5; x in [0,105], y in [0,68];
   minutes_played in [0,130]; no period 5 in fct_shots. Check: dbt build green from empty DB.
9. README quickstart, push. Check: fresh clone rebuilds end to end.

## Traps
Raw 120x80 vs SPADL 105x68 coords; apply spadl.play_left_to_right before distances; own goals; shootouts (period 5);
penalties (keep, flag); minutes for subs/red cards/extra time; nested JSON in Parquet; 360 frames are often null.

## Later (not now)
B: Wyscout public data + xG. C: xT/VAEP. D: tracking via kloppy (IDSSE, PFF WC 2022, SkillCorner). E: semantic layer + agent, Understat.
