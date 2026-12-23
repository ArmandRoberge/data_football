"""Static figures from football.duckdb. Functions return a matplotlib figure; `python plots.py` writes the PNGs."""
import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mplsoccer import Pitch, VerticalPitch


def _half_pitch():
    return VerticalPitch(half=True, pitch_type="custom", pitch_length=105, pitch_width=68, line_color="grey")


def shot_map_all(shots, title):
    """Every shot (columns x, y, is_goal) on one half pitch; SPADL coordinates, all teams attack x=105."""
    pitch = _half_pitch()
    fig, ax = pitch.draw(figsize=(7, 6))
    for goal, style in [(False, dict(c="tab:blue", alpha=0.3, s=12)), (True, dict(c="tab:red", s=25))]:
        d = shots[shots.is_goal == goal]
        pitch.scatter(d.x, d.y, ax=ax, label=f"{'goal' if goal else 'no goal'} ({len(d)})", **style)
    ax.legend(loc="lower left")
    ax.set_title(title)
    return fig


def shot_map_xg(shots, title):
    """Shots (columns x, y, is_goal, xg_model) sized by xg_model, goals filled."""
    pitch = _half_pitch()
    fig, ax = pitch.draw(figsize=(7, 6))
    for goal in [False, True]:
        g = shots[shots.is_goal == goal]
        pitch.scatter(g.x, g.y, ax=ax, s=g.xg_model * 900 + 10, edgecolors="tab:red" if goal else "tab:blue",
                      c="tab:red" if goal else "none", alpha=0.8, label="goal" if goal else "no goal")
    if len(shots):
        ax.legend(loc="lower left", markerscale=0.5)
    ax.set_title(title, fontsize=10)
    return fig


def xg_scatter(players):
    """One dot per player (columns player_name, sb_xg, own_xg)."""
    fig, ax = plt.subplots(figsize=(6, 6))
    ax.scatter(players.sb_xg, players.own_xg, s=14, alpha=0.6)
    lim = max(players.sb_xg.max(), players.own_xg.max()) * 1.05
    ax.plot([0, lim], [0, lim], "k--", lw=1)
    top = players.assign(diff=(players.own_xg - players.sb_xg).abs()).nlargest(5, "diff")
    for r in top.itertuples():
        ax.annotate(r.player_name.split()[-1], (r.sb_xg, r.own_xg), fontsize=8, xytext=(4, -8), textcoords="offset points")
    ax.set(xlabel="summed statsbomb_xg", ylabel="summed xg_model", title="Own xG vs StatsBomb xG per player", aspect="equal")
    return fig


def vaep_zone_heatmap(actions, title):
    """Summed VAEP by action start zone (columns start_x, start_y, vaep_value); attacking left to right."""
    pitch = Pitch(pitch_type="custom", pitch_length=105, pitch_width=68, line_color="grey")
    fig, ax = pitch.draw(figsize=(8, 5.5))
    stat = pitch.bin_statistic(actions.start_x, actions.start_y, values=actions.vaep_value, statistic="sum", bins=(8, 5))
    bound = max(abs(stat["statistic"]).max(), 1e-9)
    hm = pitch.heatmap(stat, ax=ax, cmap="RdBu", vmin=-bound, vmax=bound, edgecolors="white", zorder=0.5)  # below the pitch lines
    fig.colorbar(hm, ax=ax, shrink=0.7, label="summed VAEP")
    ax.set_title(title, fontsize=10)
    return fig


if __name__ == "__main__":
    con = duckdb.connect("football.duckdb", read_only=True)
    sb = con.sql("select x, y, is_goal from fct_shots where provider = 'statsbomb'").df()
    shot_map_all(sb, "All StatsBomb shots (Euro 2024, Bundesliga 2023/24)").savefig(
        "reports/shot_map_phase_a.png", dpi=120, bbox_inches="tight")

    team = "Spain"  # arbitrary: the Euro 2024 team with the most summed statsbomb_xg
    d = con.sql(f"""
        select s.x, s.y, s.is_goal, s.xg_model from fct_shots s join dim_teams t using (provider, team_id)
        join dim_games g using (provider, game_id)
        where t.team_name = '{team}' and g.competition_id = 55 and s.xg_model is not null
    """).df()
    shot_map_xg(d, f"{team}, Euro 2024: shots sized by xg_model ({int(d.is_goal.sum())} goals, {len(d)} shots, no penalties)"
                ).savefig("reports/shot_map_xg.png", dpi=120, bbox_inches="tight")

    p = con.sql("""
        select pl.player_name, sum(s.statsbomb_xg) as sb_xg, sum(s.xg_model) as own_xg
        from fct_shots s join dim_players pl using (provider, player_id)
        where s.provider = 'statsbomb' and s.xg_model is not null group by all
    """).df()
    xg_scatter(p).savefig("reports/xg_vs_statsbomb.png", dpi=120, bbox_inches="tight")
    print("ok", len(sb), len(d), len(p))
