# Phase B: own xG model
Add Wyscout public data for volume, build shot features, train with scikit-learn, benchmark vs statsbomb_xg.

## Steps (each Check must pass before the next)
B1. Wyscout ingest: socceraction PublicWyscoutLoader (downloads the dataset) -> games, teams, players
    (minutes_played), events, SPADL actions; provider='wyscout'; data/raw/wyscout/. Read the figshare
    licence first and add it to the README Data section.
    Check: row counts printed; goals reconciliation logic passes on Wyscout data.
B2. dbt: stg_wyscout__* models; marts union both providers. Rebuild fct_shots from SPADL shot actions
    (shot, shot_freekick, shot_penalty, excl. period 5) for both providers; StatsBomb-only fields
    (statsbomb_xg, freeze_frame, technique) left-joined, nullable.
    Check: all phase A tests green for both providers.
B3. fct_shot_features: distance and angle to goal (goal x=105, y=34, posts 34 +/- 3.66, SPADL coords after
    play_left_to_right), is_header, shot_type, previous_action_type, provider, is_goal. Exclude penalties.
    Check: nulls only where expected; dbt tests added.
B4. train_xg.py (scikit-learn only): logistic regression (distance, angle, is_header), then
    HistGradientBoostingClassifier on all features. Train on Wyscout, GroupKFold by game_id.
    Evaluate log loss, Brier, calibration curve on held-out Wyscout and on all StatsBomb shots;
    benchmark statsbomb_xg on the same StatsBomb shots. No resampling.
    Check: reports/xg_metrics.md table + reports/xg_calibration.png.
B5. Write predictions to data/models/xg.parquet, dbt source, add xg_model to fct_shots.
    Check: one query compares xg_model vs statsbomb_xg per player.

## Traps
Split by game, never by shot. Report Wyscout and StatsBomb metrics separately (definition drift).
Penalties out of the classifier. Keep pandas/sklearn only; no new dependencies without asking.
