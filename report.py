"""Scouting data access and the one-page player report. Read-only on football.duckdb."""
import duckdb
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

import plots

CAVEAT = ("Percentiles: vs players of the same derived role in the same provider and competition-season, above the minutes "
          "threshold. Role is derived from action positions, not official. Defensive VAEP is noisy. VAEP is never compared across providers.")


def connect():
    return duckdb.connect("football.duckdb", read_only=True)


def load_player(con, provider, comp, season, pid):
    """Everything the report needs for one player-season: profile row (Series), percentiles, shots, actions."""
    prof = con.execute("select * from player_season_profile where provider=? and competition_id=? and season_id=? and player_id=?",
                       [provider, comp, season, pid]).df().iloc[0]
    pct = con.execute("select * from player_season_percentiles where provider=? and competition_id=? and season_id=? and player_id=?",
                      [provider, comp, season, pid]).df()
    shots = con.execute("""select s.x, s.y, s.is_goal, s.xg_model from fct_shots s join dim_games g using (provider, game_id)
        where s.provider=? and g.competition_id=? and g.season_id=? and s.player_id=? and s.xg_model is not null""",
                        [provider, comp, season, pid]).df()
    acts = con.execute("""select a.start_x, a.start_y, v.vaep_value from fct_action_values v
        join fct_actions a using (provider, game_id, action_id) join dim_games g using (provider, game_id)
        where v.provider=? and g.competition_id=? and g.season_id=? and v.player_id=? and v.vaep_value is not null""",
                       [provider, comp, season, pid]).df()
    return prof, pct, shots, acts


def similar_players(con, provider, comp, season, pid, n=10, all_seasons=False):
    """Cosine similarity on z-scored per-90 vectors, same provider and role; excludes the player-season itself."""
    long = con.execute("""
        select p.provider, p.competition_id, p.season_id, p.player_id, p.role, p.metric, p.value
        from player_season_percentiles p where p.provider = ? and p.role = (
            select role from player_season_profile where provider=? and competition_id=? and season_id=? and player_id=?)
        """ + ("" if all_seasons else " and p.competition_id = ? and p.season_id = ?"),
        [provider, provider, comp, season, pid] + ([] if all_seasons else [comp, season])).df()
    wide = long.pivot(index=["competition_id", "season_id", "player_id"], columns="metric", values="value")
    z = ((wide - wide.mean()) / wide.std().replace(0, 1)).fillna(0)
    z = z.div((z ** 2).sum(axis=1) ** 0.5, axis=0)  # unit rows: dot product = cosine
    me = z.loc[(comp, season, pid)]
    sim = (z @ me).drop((comp, season, pid)).nlargest(n).rename("similarity").reset_index()
    names = con.execute("select provider, competition_id, season_id, player_id, player_name, display_name, team_name, competition_name, season_name, age, minutes from player_season_profile where provider = ?", [provider]).df()
    return sim.merge(names, on=["competition_id", "season_id", "player_id"]).sort_values("similarity", ascending=False)


def header(prof):
    age = "" if pd.isna(prof.age) else f" · age {int(prof.age)}"
    return (prof.player_name, f"{prof.team_name} · {prof.role}{age} · {prof.competition_name} {prof.season_name} · "
            f"{int(prof.minutes)} min ({prof.provider})")


def strengths(pct, n=3):
    p = pct.sort_values("percentile")
    lab = lambda d: [f"{plots.LABELS[r.metric]} ({int(round(r.percentile))})" for r in d.itertuples()]
    return lab(p.tail(n)[::-1]), lab(p.head(n))


def player_report(prof, pct, shots, acts):
    """One A4 page: header, pizza, shot map, VAEP heatmap, key numbers, strengths/weaknesses, caveat."""
    name, sub = header(prof)
    fig = plt.figure(figsize=(8.27, 11.69), facecolor="white")
    gs = fig.add_gridspec(3, 2, left=0.06, right=0.94, top=0.85, bottom=0.04, height_ratios=[1.5, 1.0, 0.45], hspace=0.22, wspace=0.12)
    fig.text(0.06, 0.955, name, fontsize=22, weight="bold", color="#222222")
    fig.text(0.06, 0.935, sub, fontsize=9.5, color="#555555")
    plots.legend_groups(fig, 0.06, 0.915)
    plots.pizza(pct, "Percentile profile", f"vs {int(pct.peer_count.min())}+ {prof.role} peers", ax=fig.add_subplot(gs[0, :], projection="polar"), kw_legend=False)
    plots.shot_map_xg(shots, f"Shots ({int(shots.is_goal.sum())} goals / {len(shots)}, no pens)", ax=fig.add_subplot(gs[1, 0]))
    plots.vaep_zone_heatmap(acts, "Summed VAEP by zone", ax=fig.add_subplot(gs[1, 1]))
    ax = fig.add_subplot(gs[2, :])
    ax.axis("off")
    good, bad = strengths(pct)
    kpi = (f"Goals {int(prof.goals)}   Assists {int(prof.assists)}   xG {prof.xg:.1f}   xT/90 {prof.xt_p90:.2f}   VAEP/90 {prof.vaep_p90:.2f}")
    ax.text(0, 0.9, kpi, fontsize=10, weight="bold", va="top")
    ax.text(0, 0.62, "Strengths: " + ", ".join(good), fontsize=9.5, color="#2e7d32", va="top")
    ax.text(0, 0.42, "Weaknesses: " + ", ".join(bad), fontsize=9.5, color="#c62828", va="top")
    ax.text(0, 0.0, CAVEAT, fontsize=6.5, color="#777777", wrap=True, va="bottom")
    return fig


def save_report(fig, path_base):
    fig.savefig(f"{path_base}.png", dpi=150)
    with PdfPages(f"{path_base}.pdf") as pdf:
        pdf.savefig(fig)


if __name__ == "__main__":
    import sys
    con = connect()
    for name, comp_like in [("Lionel%", "Spanish%"), ("Toni Kroos", "Spanish%"), ("Sergio Ramos%", "Spanish%")]:
        r = con.execute("""select provider, competition_id, season_id, player_id from player_season_profile
            where player_name like ? and competition_name like ?""", [name, comp_like]).fetchone()
        prof, pct, shots, acts = load_player(con, *r)
        fig = player_report(prof, pct, shots, acts)
        save_report(fig, f"renders/report_{prof.player_name.split()[-1]}")
        print("wrote", prof.player_name)
