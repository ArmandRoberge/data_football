# Phase C: action value and player ratings
Value every on-ball action with xT then VAEP, aggregate to player-season ratings per 90, ship a local Streamlit app.
New dependencies allowed: xgboost, streamlit. Nothing else without asking.

C1. value_actions.py: socceraction xthreat.ExpectedThreat (default grid) fitted on Wyscout SPADL actions;
    rate successful moves (pass, cross, dribble) for both providers. Save grid + per-action xT to data/models/.
    Check: reports/xt_grid.png rises towards goal; only successful moves have non-zero xT.
C2. Same script: vaep.VAEP(nb_prev_actions=3); compute_features + compute_labels per game; fit with xgboost.
    Cross-fit Wyscout in 2 folds by game_id; rate StatsBomb with a model trained on all Wyscout.
    Check: reports/vaep_metrics.md from VAEP.score; summed VAEP per team-game correlates with goal difference.
C3. dbt: action values as a source; fct_action_values keyed on action_id (xt_value, vaep_offensive,
    vaep_defensive, vaep_value); player_season_ratings per player x competition-season: minutes, actions,
    xT and VAEP per 90, non-penalty. Minutes threshold as dbt var (900 leagues, 270 tournaments).
    Check: unique action_id; no player under threshold; minutes match fct_player_minutes.
C4. app.py (streamlit, DuckDB read-only), two pages:
    Rankings: player_season_ratings sorted by VAEP per 90; filters provider, competition-season, minutes.
    Player: shot map with xg_model, VAEP heatmap by action start zone, totals vs competition median.
    Reuse figure functions from plots.py.
    Check: loads in under 5 s; one player's numbers match a direct SQL query.

Traps: never rate an action with a model that saw its game; rank within one provider and competition-season
only; show offensive and defensive VAEP separately; non-penalty ratings; app stays local (data licences).

## Status and deviations (added by the implementation session)
Done: C1 (xT), C2 (VAEP), C3 (fct_action_values, player_season_ratings), C4 (app).
- Three scripts instead of value_actions.py: train_xt.py, vaep_data.py (features, labels), train_vaep.py (models, values).
- xT is null (not 0) outside successful pass/dribble/cross; negative for backward moves.
- Wyscout is cross-fitted with 5 folds by game_id (text: 2); StatsBomb is rated by a model fit on all Wyscout.
- VAEP drops the actiontype_result_onehot feature set (157 features instead of 568) to fit in 8.6 GB RAM.
- VAEP values use socceraction's formula.value per game on our own probabilities, not VAEP.score/rate; metrics are
  sklearn log loss, Brier and AUC.
- Actions are flipped left-to-right at ingest; vaep_data.py un-flips away-team actions before computing VAEP features.
- Keys are (provider, game_id, action_id): action_id is unique only within a game. Period 5 has no VAEP values.
- fct_action_values also exposes p_scores and p_concedes.
- The VAEP 10-action horizon spans less game time in StatsBomb (more actions per game), so StatsBomb probabilities are
  over-predicted; compare players within one provider only.
- StatsBomb Bundesliga 2023/24 contains only Leverkusen's 34 games (16 players reach 900 minutes).
- C3: competition names/types come from the seed dbt/seeds/competitions.csv; thresholds are dbt vars (900 / 270).
  player_season_ratings is player x competition-season (a player moving teams mid-season is one row). Wyscout rows with null
  minutes (32) are ignored on both sides of the minutes-match test. Check: top of La Liga 2017/18 by VAEP p90 is Messi 1.11.
- C4: plots.py now exposes functions (shot_map_all, shot_map_xg, xg_scatter, vaep_zone_heatmap) used by app.py; `python plots.py` still writes the PNGs.
  test_app.py (Streamlit AppTest, no extra dependency) checks load time < 5 s and that the ranking top row and a player's p90 numbers match SQL.
- C5 (experiment, user-approved): dbt Charts 1.0.0 (beta) installed as a standalone tool (`uv tool install dbt-charts`), not a project dependency.
  `dbt_charts.yml` declares football.duckdb as a direct duckdb source (no profiles.yml, so no DBT_PROFILES_DIR clash);
  `charts/rankings.yml` has a season selector, top-15 bar, xT-vs-VAEP scatter and the ranking table. `dct validate --warehouse` passes, `dct render`
  and `dct serve` work, and the numbers match the Streamlit Rankings page (La Liga 2017/18 top row: Messi, 3,127 min, VAEP/90 1.11). The Player page stays Streamlit.
  `dct init` also installs agent skill files and edits .gitignore (renders/); the skill files were removed. dbt Charts sends anonymous usage stats unless `--no-send-anonymous-usage-stats` is passed.

- Superseded: the Streamlit app (`app.py`, `test_app.py`, `streamlit` dependency) was replaced by the NiceGUI scouting app, see docs/PLAN_SCOUTING.md. The dbt Charts board is unchanged.
