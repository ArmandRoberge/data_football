# Phase B: own xG model
Add Wyscout public data for volume, build shot features, train with scikit-learn, benchmark vs statsbomb_xg.
New dependencies allowed: scikit-learn, matplotlib, mplsoccer. Nothing else without asking.

B1. Wyscout ingest: socceraction PublicWyscoutLoader (downloads the dataset) -> games, teams, players
    (minutes_played), events, SPADL actions; provider='wyscout'; data/raw/wyscout/. Read the figshare
    licence first and add it to the README Data section.
    Check: row counts printed; goals reconciliation logic passes on Wyscout data.
B2. dbt: stg_wyscout__* models; marts union both providers. Rebuild fct_shots from SPADL shot actions
    (shot, shot_freekick, shot_penalty, outside period 5) for both providers; StatsBomb-only fields
    (statsbomb_xg, freeze_frame, technique) left-joined, nullable.
    Check: all phase A tests green for both providers.
B3. fct_shot_features: distance and angle to goal (goal x=105, y=34, posts 34 +/- 3.66, SPADL coords after
    play_left_to_right), is_header, shot_type, previous_action_type, provider, is_goal. Exclude penalties.
    Check: nulls only where expected; dbt tests added.
B4. train_xg.py: logistic regression (distance, angle, is_header), then HistGradientBoostingClassifier on all
    features. Train on Wyscout, GroupKFold by game_id. Evaluate log loss, Brier, calibration on held-out
    Wyscout and on all StatsBomb shots; benchmark statsbomb_xg on the same StatsBomb shots. No resampling.
    Check: reports/xg_metrics.md table + reports/xg_calibration.png.
B5. Predictions to data/models/xg.parquet, dbt source, xg_model added to fct_shots; plots.py draws a shot map
    and an own-xG-vs-StatsBomb-xG player scatter into reports/.
    Check: player-level comparison query runs; both PNGs exist.

Traps: split by game, never by shot; report Wyscout and StatsBomb metrics separately; penalties out of the
classifier; features only in SPADL 105x68 coords after play_left_to_right.

## Status and deviations (added by the implementation session)
All steps B1-B5 done; tags `v0.1-phase-a` (1117377) and `v0.2-phase-b` (e40a7fb). Where the build differs from the text above:
- config.yml is keyed per provider; ingest.py ingests both and prints goals reconciliation instead of failing.
- Four Wyscout league games (2499781, 2565863, 2576063, 2576181) miss a goal in the source events; they are excluded
  by id in dbt/tests/goals_reconcile.sql. Extra-time games reconcile using max(score, scoreET).
- Wyscout minutes_played outside 0-130 (extra-time games, 4 negative substitutes) is set to null (32 rows).
  StatsBomb minutes are recomputed from the event clock because socceraction double-counts first-half stoppage.
- Wyscout player 107623 (game 2057988) is missing from the lineup; skipped in one relationships test.
- Wyscout has no separate head body part: is_header uses head/other and over-counts there.
- xg_model is the logistic model (Wyscout out-of-fold, StatsBomb from a model fit on Wyscout); penalties have null xg_model.
- fct_shots.xg_model needs two dbt builds on a fresh clone (glob-conditional join on data/models/xg.parquet).
- The calibration figure is drawn by train_xg.py (B4's check needs it before B5); plots.py draws the other figures.
- SPADL actions are flipped to left-to-right per team at ingest (play_left_to_right); VAEP undoes it for away teams.
- Dependencies beyond the line above: xgboost (phase C, approved).
