"""Train VAEP scores/concedes classifiers on Wyscout; value every action; report Wyscout and StatsBomb separately."""
import duckdb
import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.calibration import calibration_curve
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from sklearn.model_selection import GroupKFold
from socceraction.vaep import formula
from xgboost import XGBClassifier

KEYS = ["provider", "game_id", "action_id"]
feats = pd.read_parquet("data/models/vaep_features.parquet")
labels = pd.read_parquet("data/models/vaep_labels.parquet")
assert feats[KEYS].equals(labels[KEYS])  # both files are written in the same order
X = feats.drop(columns=KEYS).to_numpy(dtype="float32")
wy = (feats.provider == "wyscout").to_numpy()
games = feats.game_id.to_numpy()
make = lambda: XGBClassifier(n_estimators=100, max_depth=3, tree_method="hist", n_jobs=-1, random_state=0)

proba = {}  # label -> probability for every action: Wyscout out-of-fold, StatsBomb from a model fit on all Wyscout
for label in ["scores", "concedes"]:
    y = labels[label].to_numpy()
    p = np.zeros(len(y))
    wy_idx = np.flatnonzero(wy)
    for train, test in GroupKFold(n_splits=5).split(wy_idx, groups=games[wy_idx]):  # by game, never by action
        p[wy_idx[test]] = make().fit(X[wy_idx[train]], y[wy_idx[train]]).predict_proba(X[wy_idx[test]])[:, 1]
    p[~wy] = make().fit(X[wy], y[wy]).predict_proba(X[~wy])[:, 1]
    proba[label] = p
    print(label, "done", flush=True)

rows = []
for data, mask in [("Wyscout held-out", wy), ("StatsBomb", ~wy)]:
    for label in ["scores", "concedes"]:
        y, p = labels[label].to_numpy()[mask], proba[label][mask]
        base = np.full(len(y), labels[label].to_numpy()[wy].mean())
        rows += [(data, label, name, len(y), y.sum(), log_loss(y, q), brier_score_loss(y, q), roc_auc_score(y, q))
                 for name, q in [("constant Wyscout rate", base), ("xgboost", p)]]
table = pd.DataFrame(rows, columns=["evaluated on", "label", "model", "actions", "positives", "log loss", "Brier", "AUC"])
md = "# VAEP model metrics\nxgboost (100 trees, depth 3) trained on Wyscout; Wyscout rows are 5-fold GroupKFold by game_id, "
md += "StatsBomb rows use a model fit on all Wyscout. Lower is better. Providers are not comparable (definition drift).\n\n"
md += table.to_markdown(index=False, floatfmt=".5f") + "\n"
open("reports/vaep_metrics.md", "w").write(md)
print(md)

fig, axes = plt.subplots(2, 2, figsize=(10, 9))
for i, label in enumerate(["scores", "concedes"]):
    for j, (data, mask) in enumerate([("Wyscout held-out", wy), ("StatsBomb", ~wy)]):
        frac, mean = calibration_curve(labels[label].to_numpy()[mask], proba[label][mask], n_bins=10, strategy="quantile")
        ax = axes[i, j]
        ax.plot(mean, frac, marker="o", label="xgboost")
        lim = max(mean.max(), frac.max()) * 1.05
        ax.plot([0, lim], [0, lim], "k--", lw=1, label="perfect")
        ax.set(title=f"{label} - {data}", xlabel="predicted (decile means)", ylabel="observed rate")
        ax.legend(fontsize=8)
fig.tight_layout()
fig.savefig("reports/vaep_calibration.png", dpi=120)

# per-action values, one game at a time (the formula compares each action with the previous one)
actions = duckdb.connect("football.duckdb", read_only=True).sql(
    "select provider, game_id, action_id, team_id, time_seconds, type_name, result_name "
    "from fct_actions where period_id != 5 order by provider, game_id, action_id").df()
assert actions[KEYS].equals(feats[KEYS])
actions["p_scores"], actions["p_concedes"] = proba["scores"], proba["concedes"]
parts = []
for _, g in actions.groupby(["provider", "game_id"], sort=False):
    g = g.reset_index(drop=True)
    parts.append(formula.value(g, g.p_scores, g.p_concedes).set_index(g.index))
values = pd.concat([actions[KEYS + ["p_scores", "p_concedes"]], pd.concat(parts, ignore_index=True)], axis=1)
values.to_parquet("data/models/vaep.parquet", index=False)
print(f"data/models/vaep.parquet: {len(values)} rows")

# summed VAEP per team-game should track goal difference
con = duckdb.connect("football.duckdb", read_only=True)
tg = values.assign(team_id=actions.team_id).groupby(["provider", "game_id", "team_id"]).vaep_value.sum().reset_index()
gd = con.sql("""
    select provider, game_id, home_team_id as team_id, home_score - away_score as goal_diff from dim_games
    union all select provider, game_id, away_team_id, away_score - home_score from dim_games""").df()
tg = tg.merge(gd, on=["provider", "game_id", "team_id"])
corr = tg.groupby("provider").apply(lambda d: d.vaep_value.corr(d.goal_diff), include_groups=False)
with open("reports/vaep_metrics.md", "a") as f:
    f.write("\nCorrelation of summed VAEP per team-game with goal difference: "
            + ", ".join(f"{p} r={r:.3f} (n={(tg.provider == p).sum()})" for p, r in corr.items()) + "\n")
print(corr.round(3).to_dict())
print(values.groupby("provider")[["offensive_value", "defensive_value", "vaep_value"]].sum().round(1))
