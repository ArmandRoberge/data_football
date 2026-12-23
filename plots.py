"""Static figures from football.duckdb: shot maps and own xG vs StatsBomb xG per player."""
import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mplsoccer import VerticalPitch

con = duckdb.connect("football.duckdb", read_only=True)
pitch = lambda: VerticalPitch(half=True, pitch_type="custom", pitch_length=105, pitch_width=68, line_color="grey")

# 1. every StatsBomb shot, SPADL coordinates (all teams attack the goal at x=105)
shots = con.sql("select x, y, is_goal from fct_shots where provider = 'statsbomb'").df()
fig, ax = pitch().draw(figsize=(7, 6))
for goal, style in [(False, dict(c="tab:blue", alpha=0.3, s=12)), (True, dict(c="tab:red", s=25))]:
    d = shots[shots.is_goal == goal]
    pitch().scatter(d.x, d.y, ax=ax, label=f"{'goal' if goal else 'no goal'} ({len(d)})", **style)
ax.legend(loc="lower left"); ax.set_title("All StatsBomb shots (Euro 2024, Bundesliga 2023/24)")
fig.savefig("reports/shot_map_phase_a.png", dpi=120, bbox_inches="tight")

# 2. one team, marker size = xg_model, goals filled (penalties have no xg_model and are left out)
team = "Spain"
d = con.sql(f"""
    select s.x, s.y, s.is_goal, s.xg_model from fct_shots s join dim_teams t using (provider, team_id)
    join dim_games g using (provider, game_id)
    where t.team_name = '{team}' and g.competition_id = 55 and s.xg_model is not null
""").df()
fig, ax = pitch().draw(figsize=(7, 6))
for goal in [False, True]:
    g = d[d.is_goal == goal]
    pitch().scatter(g.x, g.y, ax=ax, s=g.xg_model * 900 + 10, edgecolors="tab:red" if goal else "tab:blue",
                    c="tab:red" if goal else "none", alpha=0.8, label="goal" if goal else "no goal")
ax.legend(loc="lower left", markerscale=0.5)
ax.set_title(f"{team}, Euro 2024: shots sized by xg_model ({int(d.is_goal.sum())} goals, {len(d)} shots, no penalties)")
fig.savefig("reports/shot_map_xg.png", dpi=120, bbox_inches="tight")

# 3. own xG vs StatsBomb xG, one dot per StatsBomb player (non-penalty shots)
p = con.sql("""
    select pl.player_name, sum(s.statsbomb_xg) as sb_xg, sum(s.xg_model) as own_xg
    from fct_shots s join dim_players pl using (provider, player_id)
    where s.provider = 'statsbomb' and s.xg_model is not null group by all
""").df()
fig, ax = plt.subplots(figsize=(6, 6))
ax.scatter(p.sb_xg, p.own_xg, s=14, alpha=0.6)
lim = max(p.sb_xg.max(), p.own_xg.max()) * 1.05
ax.plot([0, lim], [0, lim], "k--", lw=1)
for r in p.assign(diff=(p.own_xg - p.sb_xg).abs()).nlargest(5, "diff").itertuples():
    ax.annotate(r.player_name.split()[-1], (r.sb_xg, r.own_xg), fontsize=8, xytext=(4, -8), textcoords="offset points")
ax.set(xlabel="summed statsbomb_xg", ylabel="summed xg_model", title="Own xG vs StatsBomb xG per player", aspect="equal")
fig.savefig("reports/xg_vs_statsbomb.png", dpi=120, bbox_inches="tight")
print("ok", len(shots), len(d), len(p))
