"""Train xG models on Wyscout shots; evaluate on held-out Wyscout and on StatsBomb; benchmark statsbomb_xg."""
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss
from sklearn.model_selection import GroupKFold

SIMPLE = ["distance", "angle", "is_header"]
ALL = SIMPLE + ["shot_type", "previous_action_type"]

shots = duckdb.connect("football.duckdb", read_only=True).sql("""
    select f.*, s.statsbomb_xg
    from fct_shot_features f join fct_shots s using (provider, game_id, action_id)
""").df()
for c in ["shot_type", "previous_action_type"]:
    shots[c] = shots[c].astype("category")
shots["is_header"] = shots.is_header.astype(int)
wy, sb = shots[shots.provider == "wyscout"].reset_index(drop=True), shots[shots.provider == "statsbomb"]

models = {
    "logistic (distance, angle, header)": (SIMPLE, lambda: LogisticRegression(max_iter=1000)),
    "gradient boosting (all features)": (
        ALL,
        lambda: HistGradientBoostingClassifier(categorical_features="from_dtype", early_stopping=False, random_state=0),
    ),
}

preds = {"Wyscout held-out": {}, "StatsBomb": {"statsbomb_xg": sb.statsbomb_xg}}
for name, (cols, make) in models.items():
    oof = pd.Series(0.0, index=wy.index)
    for train, test in GroupKFold(n_splits=5).split(wy, groups=wy.game_id):  # split by game, never by shot
        oof.iloc[test] = make().fit(wy.loc[train, cols], wy.loc[train, "is_goal"]).predict_proba(wy.loc[test, cols])[:, 1]
    preds["Wyscout held-out"][name] = oof
    preds["StatsBomb"][name] = make().fit(wy[cols], wy.is_goal).predict_proba(sb[cols])[:, 1]

truth = {"Wyscout held-out": wy.is_goal, "StatsBomb": sb.is_goal}
rows = [
    (data, name, len(truth[data]), truth[data].sum(), log_loss(truth[data], p), brier_score_loss(truth[data], p))
    for data, by_model in preds.items()
    for name, p in by_model.items()
]
table = pd.DataFrame(rows, columns=["evaluated on", "model", "shots", "goals", "log loss", "Brier"])
md = "# xG model metrics\nTrained on Wyscout (non-penalty shots); Wyscout rows are 5-fold GroupKFold by game_id, "
md += "StatsBomb rows use a model fit on all Wyscout. Lower is better. Wyscout and StatsBomb are not comparable (definition drift).\n\n"
md += table.to_markdown(index=False, floatfmt=".4f") + "\n"
open("reports/xg_metrics.md", "w").write(md)
print(md)

# xg_model = logistic: as good as boosting on Wyscout and better on StatsBomb. Wyscout values are
# out-of-fold, StatsBomb values come from a model that never saw StatsBomb. Penalties get no xg_model.
name = "logistic (distance, angle, header)"
out = pd.concat([
    wy[["provider", "game_id", "action_id"]].assign(xg_model=preds["Wyscout held-out"][name].values),
    sb[["provider", "game_id", "action_id"]].assign(xg_model=preds["StatsBomb"][name]),
])
Path("data/models").mkdir(parents=True, exist_ok=True)
out.to_parquet("data/models/xg.parquet", index=False)
print(f"data/models/xg.parquet: {len(out)} rows")

fig, axes = plt.subplots(1, 2, figsize=(11, 5), sharey=True)
for ax, (data, by_model) in zip(axes, preds.items()):
    for name, p in by_model.items():
        frac, mean = calibration_curve(truth[data], p, n_bins=10, strategy="quantile")
        ax.plot(mean, frac, marker="o", label=name)
    ax.plot([0, 0.6], [0, 0.6], "k--", lw=1, label="perfect")
    ax.set(title=data, xlabel="predicted xG (decile means)")
axes[0].set_ylabel("observed goal rate")
for ax in axes:
    ax.legend(fontsize=8)
fig.tight_layout()
fig.savefig("reports/xg_calibration.png", dpi=120)
