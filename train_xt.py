"""Fit expected threat (xT) on Wyscout actions, rate all actions of both providers."""
from pathlib import Path

import duckdb
import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mplsoccer import Pitch
from socceraction.xthreat import ExpectedThreat

con = duckdb.connect("football.duckdb", read_only=True)
actions = con.sql("select * from fct_actions order by provider, game_id, action_id").df()

xt = ExpectedThreat(l=16, w=12).fit(actions[(actions.provider == "wyscout") & (actions.period_id != 5)])
actions["xt_value"] = xt.rate(actions)  # null for anything but successful moves

Path("data/models").mkdir(parents=True, exist_ok=True)
actions[["provider", "game_id", "action_id", "xt_value"]].to_parquet("data/models/xt.parquet", index=False)
xt.save_model("data/models/xt_grid.json", overwrite=True)
print(f"data/models/xt.parquet: {len(actions)} rows, {actions.xt_value.notna().sum()} rated")

# xT.xT is (w, l): row 0 is y=0, column 0 is x=0. Own goal is x=0, opponent goal x=105.
print("grid mean by x column (own goal -> opponent goal):")
print(np.round(xt.xT.mean(axis=0), 3))

pitch = Pitch(pitch_type="custom", pitch_length=105, pitch_width=68, line_color="white", linewidth=1)
fig, ax = pitch.draw(figsize=(9, 6))
im = ax.imshow(xt.xT, extent=(0, 105, 0, 68), origin="lower", cmap="magma", zorder=0.5)  # row 0 is y=0
fig.colorbar(im, ax=ax, shrink=0.7, label="xT")
ax.set_title("Expected threat grid (16x12, fit on Wyscout); attacking left to right")
fig.savefig("reports/xt_grid.png", dpi=120, bbox_inches="tight")

per90 = con.sql("""
    select provider, player_id, sum(minutes_played) as minutes from fct_player_minutes group by all
""").df()
sums = actions.groupby(["provider", "player_id"]).xt_value.sum().reset_index()
names = con.sql("select provider, player_id, player_name from dim_players").df()
top = sums.merge(per90, on=["provider", "player_id"]).merge(names, on=["provider", "player_id"])
top = top[(top.provider == "wyscout") & (top.minutes >= 900)].assign(xt_per90=lambda d: d.xt_value / d.minutes * 90)
print("\ntop 10 Wyscout players by xT per 90 (min 900 min):")
print(top.nlargest(10, "xt_per90")[["player_name", "minutes", "xt_value", "xt_per90"]].round(2).to_string(index=False))
