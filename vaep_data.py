"""VAEP features (game state of the last 3 actions) and labels (scores / concedes in the next 10 actions)."""
from pathlib import Path

import duckdb
import pandas as pd
from socceraction.vaep import VAEP
from socceraction.vaep import features as fs

# The 138-column actiontype x result one-hot makes features 3.5x wider; trees can combine type and result.
xfns = [f for f in VAEP().xfns if f is not fs.actiontype_result_onehot]
vaep = VAEP(xfns=xfns, nb_prev_actions=3)

actions = duckdb.connect("football.duckdb", read_only=True).sql("""
    select a.*, g.home_team_id
    from fct_actions a join dim_games g using (provider, game_id)
    where a.period_id != 5 order by provider, game_id, action_id
""").df()
# ingest flipped every team to attack left-to-right; VAEP expects the original SPADL orientation
# (home left-to-right, away right-to-left) and flips game states itself, so undo our flip for the away team.
away = actions.team_id != actions.home_team_id
for c, size in [("start_x", 105), ("end_x", 105), ("start_y", 68), ("end_y", 68)]:
    actions.loc[away, c] = size - actions.loc[away, c]
sh = actions[actions.type_name.isin(["shot", "shot_freekick"])]
print("mean shot start_x, home vs away (expect both high only after VAEP's own flip; raw: home high, away low):",
      sh[~away[sh.index]].start_x.mean().round(1), sh[away[sh.index]].start_x.mean().round(1))

feats, labels = [], []
for (provider, game_id), g in actions.groupby(["provider", "game_id"], sort=False):
    game = pd.Series({"home_team_id": g.home_team_id.iloc[0]})
    keys = g[["provider", "game_id", "action_id"]].reset_index(drop=True)
    X = vaep.compute_features(game, g.reset_index(drop=True))
    X = X.astype({c: "float32" for c in X.columns[X.dtypes == "float64"]})
    feats.append(pd.concat([keys, X], axis=1))
    labels.append(pd.concat([keys, vaep.compute_labels(game, g.reset_index(drop=True))], axis=1))
feats, labels = pd.concat(feats, ignore_index=True), pd.concat(labels, ignore_index=True)

Path("data/models").mkdir(parents=True, exist_ok=True)
feats.to_parquet("data/models/vaep_features.parquet", index=False)
labels.to_parquet("data/models/vaep_labels.parquet", index=False)

print(f"features: {feats.shape}, labels: {labels.shape}")
print("label rate by provider:\n", labels.groupby("provider")[["scores", "concedes"]].mean().round(4))
nulls = feats.isna().sum()
print("columns with nulls:", nulls[nulls > 0].to_dict() or "none")
