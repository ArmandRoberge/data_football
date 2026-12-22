# Phase C: action values (xT and VAEP)
Value every on-ball action: xT (grid model) and VAEP (two xgboost classifiers), fit on Wyscout, StatsBomb reported separately.

## Steps (each Check must pass before the next)
C1. train_xt.py: socceraction ExpectedThreat (16x12 grid) fit on Wyscout SPADL actions (excl. period 5);
    rate every action of both providers -> data/models/xt.parquet (provider, game_id, action_id, xt_value),
    grid -> data/models/xt_grid.json.
    Check: grid rises toward the opponent goal; top players by xT per 90 (min 900 min) look sensible.
C2. VAEP features and labels: socceraction.vaep features (game state of the last 3 actions) and labels
    (scores / concedes within the next 10 actions) on both providers.
    Check: label rates plausible; features have no nulls beyond the first actions of a game.
C3. train_vaep.py: two xgboost classifiers (scores, concedes) trained on Wyscout, GroupKFold by game_id;
    vaep_value per action with socceraction's formula; Wyscout held-out and StatsBomb reported separately.
    Check: reports/vaep_metrics.md (log loss, Brier) + calibration plot; data/models/vaep.parquet.
C4. dbt: source + fct_action_values (xt_value, vaep_value per action, provider); tests; README.
    Check: dbt build green; one query compares xT and VAEP per player per 90.

## Traps
Split by game, never by action. Wyscout and StatsBomb are separate evaluations (definition drift).
xT needs left-to-right SPADL (done in ingest). Same two-build bootstrap as xg_model: dbt reads model files.
Per-90 uses fct_player_minutes (Wyscout minutes are null for 32 rows). No dependencies beyond xgboost.
