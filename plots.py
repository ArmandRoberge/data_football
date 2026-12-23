"""Static figures from football.duckdb. Functions return a matplotlib figure; `python plots.py` writes the PNGs."""
import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mplsoccer import Pitch, VerticalPitch


def _half_pitch():
    return VerticalPitch(half=True, pitch_type="custom", pitch_length=105, pitch_width=68, line_color="grey")


def _draw(pitch, ax, figsize):
    if ax is None:
        return pitch.draw(figsize=figsize)
    pitch.draw(ax=ax)
    return ax.figure, ax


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


def shot_map_xg(shots, title, ax=None):
    """Shots (columns x, y, is_goal, xg_model) sized by xg_model, goals filled. Draws on `ax` if given."""
    pitch = _half_pitch()
    fig, ax = _draw(pitch, ax, (7, 6))
    for goal in [False, True]:
        g = shots[shots.is_goal == goal]
        pitch.scatter(g.x, g.y, ax=ax, s=g.xg_model * 900 + 10, edgecolors="tab:red" if goal else "tab:blue",
                      c="tab:red" if goal else "none", alpha=0.8, label="goal" if goal else "no goal")
    ax.set_ylim(62, 106)  # crop the empty own half; shots are almost all inside the final 40 m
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


def vaep_zone_heatmap(actions, title, ax=None):
    """Summed VAEP by action start zone (columns start_x, start_y, vaep_value); attacking left to right."""
    pitch = Pitch(pitch_type="custom", pitch_length=105, pitch_width=68, line_color="grey")
    fig, ax = _draw(pitch, ax, (8, 5.5))
    stat = pitch.bin_statistic(actions.start_x, actions.start_y, values=actions.vaep_value, statistic="sum", bins=(8, 5))
    bound = max(abs(stat["statistic"]).max(), 1e-9)
    hm = pitch.heatmap(stat, ax=ax, cmap="RdBu", vmin=-bound, vmax=bound, edgecolors="white", zorder=0.5)  # below the pitch lines
    fig.colorbar(hm, ax=ax, shrink=0.7, label="summed VAEP")
    ax.set_title(title, fontsize=10)
    return fig


PALETTE = {"Attacking": "#d1495b", "Possession": "#2e86ab", "Defending": "#59a14f"}
LABELS = {
    "goals_p90": "Goals", "shots_p90": "Shots", "xg_p90": "xG", "xg_per_shot": "xG/shot", "xt_p90": "xT",
    "vaep_offensive_p90": "Off. VAEP", "passes_p90": "Passes", "pass_completion": "Pass %",
    "key_passes_p90": "Key passes", "assists_p90": "Assists", "progressive_passes_p90": "Prog. passes",
    "take_ons_won_p90": "Dribbles won", "tackles_p90": "Tackles", "interceptions_p90": "Interceptions",
    "clearances_p90": "Clearances", "vaep_defensive_p90": "Def. VAEP",
}


def pizza(pct, title, subtitle="", ax=None, kw_legend=True):
    """FBref-style pizza. `pct` has columns metric, metric_group, percentile, value (one row per metric)."""
    from mplsoccer import PyPizza
    pct = pct.assign(g=pct.metric_group.map(list(PALETTE).index)).sort_values(["g", "metric"], kind="stable")
    baker = PyPizza(params=[LABELS[m] for m in pct.metric], background_color="white", straight_line_color="white",
                    last_circle_color="#cccccc", other_circle_color="#e5e5e5", inner_circle_size=8)
    colors = [PALETTE[g] for g in pct.metric_group]
    kw = dict(slice_colors=colors, value_colors=["white"] * len(colors), value_bck_colors=colors, blank_alpha=0.25,
              kwargs_slices=dict(edgecolor="white", linewidth=1.5),
              kwargs_params=dict(color="#222222", fontsize=8), kwargs_values=dict(color="white", fontsize=8,
              bbox=dict(edgecolor="white", facecolor="grey", boxstyle="round,pad=0.2", lw=1)))
    vals = [int(round(v)) for v in pct.percentile]
    if ax is None:
        fig, ax = baker.make_pizza(vals, figsize=(7, 7.4), **kw)
    else:
        baker.make_pizza(vals, ax=ax, **kw)
        fig = ax.figure
    if title:
        ax.set_title(f"{title}\n{subtitle}", fontsize=10, pad=18, color="#222222")
    if fig is not None and kw_legend:
        legend_groups(fig, 0.28, 0.02)
    return fig


def legend_groups(fig, x, y):
    for i, g in enumerate(PALETTE):
        fig.text(x + 0.14 * i, y, "\u25cf " + g, color=PALETTE[g], fontsize=9)


def compare_chart(a, b, names, subtitle=""):
    """Two players' percentiles as a dumbbell chart (a radar was unreadable with 16 metrics). a, b: frames metric, metric_group, percentile."""
    m = a.merge(b, on=["metric", "metric_group"], suffixes=("_a", "_b"))
    m["g"] = m.metric_group.map(list(PALETTE).index)
    m = m.sort_values(["g", "metric"], ascending=[False, False], kind="stable").reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(7, 7), layout="constrained")
    ax.hlines(m.index, m.percentile_a, m.percentile_b, color="#bbbbbb", lw=3, zorder=1)
    ax.scatter(m.percentile_a, m.index, s=70, color="#d1495b", label=names[0], zorder=2)
    ax.scatter(m.percentile_b, m.index, s=70, color="#2e86ab", label=names[1], zorder=2)
    ax.set_yticks(m.index, [LABELS[x] for x in m.metric])
    for t, g in zip(ax.get_yticklabels(), m.metric_group):
        t.set_color(PALETTE[g])
    ax.set(xlim=(-3, 103), xlabel="percentile in peer group")
    ax.grid(axis="x", color="#e5e5e5")
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="lower right")
    ax.set_title(f"{names[0]} vs {names[1]}\n{subtitle}", fontsize=10)
    return fig


# ---- ECharts option builders for the NiceGUI app (the PDF report keeps the matplotlib figures above) ----
ROLE_COLORS = {"FWD": "#e5484d", "MID": "#3e63dd", "DEF": "#30a46c", "GK": "#f5a524"}


def _fmt(metric, v):
    return f"{v * 100:.0f}%" if metric == "pass_completion" else f"{v:.2f}"


def _theme(dark):
    return dict(text="#a3adbd" if dark else "#5b6473", grid="#2a323e" if dark else "#e6e8ec", strong="#e6e9ef" if dark else "#14171f")


def pizza_option(pct, dark=False):
    """Polar bar 'pizza': pct has metric, metric_group, percentile, value."""
    t = _theme(dark)
    pct = pct.assign(g=pct.metric_group.map(list(PALETTE).index)).sort_values(["g", "metric"], kind="stable")
    data = [{"value": round(r.percentile, 1), "name": LABELS[r.metric], "raw": _fmt(r.metric, r.value),
             "itemStyle": {"color": PALETTE[r.metric_group], "borderRadius": 3}} for r in pct.itertuples()]
    return {
        "animationDuration": 500,
        "tooltip": {"trigger": "item", ":formatter": "p => `<b>${p.name}</b><br/>Percentile: ${p.value}<br/>Per 90: ${p.data.raw}`"},
        "polar": {"radius": ["9%", "70%"]},
        "angleAxis": {"type": "category", "data": [d["name"] for d in data], "startAngle": 90 + 180 / len(data),
                      "axisLine": {"show": False}, "axisTick": {"show": False},
                      "axisLabel": {"color": t["text"], "fontSize": 11, "margin": 8}},
        "radiusAxis": {"min": 0, "max": 100, "axisLine": {"show": False}, "axisTick": {"show": False}, "axisLabel": {"show": False},
                       "splitLine": {"lineStyle": {"color": t["grid"], "type": "dashed"}}},
        "series": [{"type": "bar", "coordinateSystem": "polar", "data": data, "barCategoryGap": "6%", "showBackground": True,
                    "backgroundStyle": {"color": t["grid"], "opacity": 0.45},
                    "label": {"show": True, "position": "middle", "color": "#fff", "fontSize": 11, "fontWeight": 600,
                              ":formatter": "p => p.value >= 14 ? Math.round(p.value) : ''"}}],
    }


def compare_option(a, b, names, dark=False):
    """Dumbbell: a, b frames (metric, metric_group, percentile) over the same metrics."""
    t = _theme(dark)
    m = a.merge(b, on=["metric", "metric_group"], suffixes=("_a", "_b"))
    m["g"] = m.metric_group.map(list(PALETTE).index)
    m = m.sort_values(["g", "metric"], kind="stable")
    cats = [LABELS[x] for x in m.metric]
    lo = [min(x, y) for x, y in zip(m.percentile_a, m.percentile_b)]
    hi = [abs(x - y) for x, y in zip(m.percentile_a, m.percentile_b)]
    dot = lambda name, col, vals: {"name": name, "type": "scatter", "symbolSize": 13, "itemStyle": {"color": col},
                                   "data": [[round(v, 1), c] for v, c in zip(vals, cats)], "z": 3,
                                   "tooltip": {":formatter": "p => `${p.seriesName}<br/>${p.value[1]}: ${p.value[0]}`"}}
    return {
        "animationDuration": 400,
        "legend": {"data": list(names), "top": 0, "textStyle": {"color": t["text"]}},
        "tooltip": {"trigger": "item"},
        "grid": {"left": 110, "right": 24, "top": 36, "bottom": 28},
        "xAxis": {"type": "value", "min": 0, "max": 100, "axisLabel": {"color": t["text"]}, "splitLine": {"lineStyle": {"color": t["grid"]}}},
        "yAxis": {"type": "category", "data": cats, "inverse": True, "axisLabel": {"color": t["text"], "fontSize": 12},
                  "axisLine": {"show": False}, "axisTick": {"show": False}},
        "series": [
            {"type": "bar", "stack": "r", "data": lo, "itemStyle": {"color": "transparent"}, "silent": True, "barWidth": 4},
            {"type": "bar", "stack": "r", "data": hi, "itemStyle": {"color": t["grid"] if not dark else "#3a4454"}, "silent": True, "barWidth": 4},
            dot(names[0], "#e5484d", list(m.percentile_a)), dot(names[1], "#3e63dd", list(m.percentile_b)),
        ],
    }


def needs_option(needs, selected, dark=False):
    """Bars of the team's percentile per metric; needs has metric, metric_group, team_pct; selected = set of metrics."""
    t = _theme(dark)
    n = needs.head(10)
    data = [{"value": round(r.team_pct, 1), "itemStyle": {"color": PALETTE[r.metric_group], "opacity": 1 if r.metric in selected else 0.3,
                                                         "borderRadius": [0, 4, 4, 0]}} for r in n.itertuples()]
    return {
        "animationDuration": 300,
        "tooltip": {"trigger": "item", ":formatter": "p => `${p.name}: ${p.value}`"},
        "grid": {"left": 110, "right": 40, "top": 8, "bottom": 22},
        "xAxis": {"type": "value", "min": 0, "max": 100, "axisLabel": {"color": t["text"]}, "splitLine": {"lineStyle": {"color": t["grid"]}}},
        "yAxis": {"type": "category", "data": [LABELS[m] for m in n.metric], "inverse": True, "axisLabel": {"color": t["text"]},
                  "axisLine": {"show": False}, "axisTick": {"show": False}},
        "series": [{"type": "bar", "data": data, "barWidth": 14, "label": {"show": True, "position": "right", "color": t["text"]},
                    "markLine": {"silent": True, "symbol": "none", "label": {"show": False}, "data": [{"xAxis": 50}],
                                 "lineStyle": {"color": t["text"], "type": "dashed", "opacity": 0.6}}}],
    }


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
