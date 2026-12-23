"""Scouting and recruitment app (NiceGUI) over football.duckdb, read-only. Local only until data licences allow redistribution.
Run: uv run python scout.py  ->  http://localhost:8080"""
import io
import re
import tempfile
from pathlib import Path

import matplotlib.pyplot as plt
from fastapi.responses import FileResponse
from nicegui import app, ui

import plots
import recruit
import report

CON = report.connect()
CAVEATS = ("Historical open data only (Wyscout 2016-18, StatsBomb 2023-24). Role is derived from action positions. "
           "Age exists for Wyscout only. Defensive VAEP is noisy. VAEP is never compared across providers.")

CSS = """
:root{--bg:#f6f7f9;--surface:#fff;--border:#e6e8ec;--text:#14171f;--muted:#6b7280;--accent:#0f766e;--hover:#f1f3f6}
body.body--dark{--bg:#0e1116;--surface:#161b22;--border:#262d38;--text:#e6e9ef;--muted:#8b95a5;--accent:#2dd4bf;--hover:#1d242d}
body{background:var(--bg);color:var(--text);font-family:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
.nicegui-content{max-width:1240px;margin:0 auto;width:100%;padding:24px;gap:16px}
.q-card{background:var(--surface);color:var(--text);border:1px solid var(--border);box-shadow:none!important;border-radius:14px}
.q-header{background:var(--surface)!important;color:var(--text)!important;border-bottom:1px solid var(--border)}
.nav a{color:var(--muted);text-decoration:none;font-weight:500;padding:6px 12px;border-radius:8px}
.nav a:hover{background:var(--hover)} .nav a.on{color:var(--text);background:var(--hover)}
.brand{font-weight:800;letter-spacing:-.02em;font-size:18px;color:var(--text);text-decoration:none}
.brand b{color:var(--accent)}
.muted{color:var(--muted)} .h1{font-size:30px;font-weight:800;letter-spacing:-.02em;line-height:1.1}
.h2{font-size:16px;font-weight:700} .small{font-size:12px;color:var(--muted)}
.pill{display:inline-block;padding:2px 9px;border-radius:999px;font-size:11px;font-weight:700;color:#fff;letter-spacing:.03em}
.pill-FWD{background:#e5484d}.pill-MID{background:#3e63dd}.pill-DEF{background:#30a46c}.pill-GK{background:#f5a524}
.ag-cell .pill{display:inline-flex;align-items:center;height:20px;line-height:20px;padding:0 10px}
.kpi{padding:14px 18px;flex:1} .kpi .v{font-size:24px;font-weight:800;letter-spacing:-.02em} .kpi .l{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted)}
.svgbox svg{width:100%;height:auto;display:block}
.q-tab-panels,.q-tab-panel{background:transparent!important;padding:0}
.q-tabs .q-tab{text-transform:none;font-weight:600}
.ag-theme-quartz,.ag-theme-quartz-auto-dark{--ag-font-family:Inter,-apple-system,"Segoe UI",sans-serif;--ag-border-radius:12px}
.ag-row{cursor:pointer}
.sub{font-size:11px;color:var(--muted);line-height:1.1}
.bar{height:6px;border-radius:3px;background:var(--border);width:70px;display:inline-block;vertical-align:middle}
.bar i{display:block;height:6px;border-radius:3px;background:var(--accent)}
a.row{display:block;text-decoration:none;color:inherit;border-radius:10px;padding:8px 10px}
a.row:hover{background:var(--hover)}
.q-field--outlined .q-field__control{border-radius:10px}
"""

NAV = [("Players", "/"), ("Compare", "/compare"), ("Recruitment", "/recruit")]


def q(sql, *params):
    return CON.cursor().execute(sql, list(params)).df()


def key(r):
    return f"{r.provider}/{r.competition_id}/{r.season_id}/{r.player_id}"


def parse(k):
    p, c, s, i = k.split("/")
    return p, int(c), int(s), int(i)


def is_dark():
    flag = ui.context.client.request.query_params.get("dark")  # ?dark=1 / ?dark=0 sets the theme (also handy for screenshots)
    if flag is not None:
        app.storage.user["dark"] = flag == "1"
    return bool(app.storage.user.get("dark", False))


def toggle_dark():
    app.storage.user["dark"] = not is_dark()
    ui.navigate.reload()


def shell(active, title=None, subtitle=None):
    ui.add_css(CSS)
    ui.dark_mode(is_dark())
    ui.colors(primary="#0f766e")
    with ui.header().classes("items-center justify-between px-6 py-2"):
        with ui.row().classes("items-center gap-8"):
            ui.html('<a class="brand" href="/">scout<b>.</b></a>', sanitize=False)
            with ui.row().classes("nav gap-1"):
                for label, href in NAV:
                    ui.html(f'<a href="{href}" class="{"on" if label == active else ""}">{label}</a>', sanitize=False)
        ui.button(icon="light_mode" if is_dark() else "dark_mode", on_click=toggle_dark).props("flat round dense")
    if title:
        with ui.column().classes("gap-1"):
            ui.label(title).classes("h1")
            if subtitle:
                ui.label(subtitle).classes("muted")
    return is_dark()


def footer():
    ui.separator().classes("mt-6")
    ui.label(CAVEATS).classes("small")


def pill(role):
    ui.html(f'<span class="pill pill-{role}">{role}</span>', sanitize=False)


def card_head(title, sub=None):
    ui.label(title).classes("h2")
    if sub:
        ui.label(sub).classes("small -mt-2")


def svg(make_fig):
    """Render a matplotlib figure as transparent inline SVG with muted text, so it sits in light and dark cards."""
    with plt.rc_context({"text.color": "#8b95a5", "axes.labelcolor": "#8b95a5", "xtick.color": "#8b95a5", "ytick.color": "#8b95a5",
                         "legend.frameon": False, "axes.edgecolor": "#8b95a5"}):
        fig = make_fig()
        buf = io.StringIO()
        fig.savefig(buf, format="svg", transparent=True, bbox_inches="tight")
    plt.close(fig)
    ui.html(re.sub(r"^.*?(?=<svg)", "", buf.getvalue(), flags=re.S), sanitize=False).classes("svgbox w-full")


def kpi(label, value):
    with ui.card().classes("kpi"):
        ui.label(str(value)).classes("v")
        ui.label(label).classes("l")


def grid_theme_dark():
    return None  # NiceGUI switches AG Grid light/dark with the page dark mode


# ---------------------------------------------------------------- players
@ui.page("/")
def home():
    shell("Players", "Player scouting", "Percentile profiles, similar players and one-page reports. Pick a competition-season, then click a player.")
    prof = q("select * from player_season_profile")
    seasons = {f"{r.competition_name} {r.season_name} ({r.provider})": (r.provider, r.competition_id, r.season_id)
               for r in prof[["provider", "competition_id", "season_id", "competition_name", "season_name"]].drop_duplicates().itertuples()}
    first = next(k for k in sorted(seasons) if k.startswith("Spanish"))  # VAEP is provider-scaled: default to one competition-season
    with ui.card().classes("w-full gap-3"):
        with ui.row().classes("items-center gap-4 w-full no-wrap"):
            search = ui.input(placeholder="Search a player or team").props("outlined dense clearable").props("prepend-icon=search").classes("grow")
            season = ui.select({"All": "All competitions", **{k: k for k in sorted(seasons)}}, value=first).props("outlined dense").classes("w-80")
        with ui.row().classes("items-center gap-5"):
            role = ui.toggle(["All", "FWD", "MID", "DEF", "GK"], value="All").props("no-caps unelevated dense color=grey-3 text-color=grey-8 toggle-color=primary")
            minutes = ui.number("Min. minutes", value=0, min=0, step=100).props("outlined dense").classes("w-32")
            age_lo = ui.number("Age from", value=15, min=15, max=45).props("outlined dense").classes("w-28")
            age_hi = ui.number("to", value=45, min=15, max=45).props("outlined dense").classes("w-24")
            ui.label("Age: Wyscout only").classes("small")
    cols = [
        {"headerName": "Player", "field": "display_name", "pinned": "left", "width": 240,
         ":cellRenderer": "p => `<div style='line-height:1.25;padding:6px 0'><b>${p.value}</b><div class='sub'>${p.data.team_name}</div></div>`"},
        {"headerName": "Competition", "field": "comp", "width": 280},
        {"headerName": "Role", "field": "role", "width": 90, ":cellRenderer": "p => `<span class='pill pill-${p.value}'>${p.value}</span>`"},
        {"headerName": "Age", "field": "age", "width": 80, ":valueFormatter": "p => p.value ?? '\u2013'", "type": "rightAligned"},
        {"headerName": "Min", "field": "minutes", "width": 90, "type": "rightAligned"},
        {"headerName": "Goals", "field": "goals", "width": 90, "type": "rightAligned"},
        {"headerName": "Ast", "field": "assists", "width": 80, "type": "rightAligned"},
        {"headerName": "xG", "field": "xg", "width": 80, "type": "rightAligned"},
        {"headerName": "xT/90", "field": "xt_p90", "width": 95, "type": "rightAligned"},
        {"headerName": "VAEP/90", "field": "vaep_p90", "width": 170, "sort": "desc",
         ":cellRenderer": "p => `<span class='bar'><i style='width:${p.data.vaep_pct}%'></i></span> <span style='margin-left:8px'>${p.value}</span>`"},
    ]
    grid = ui.aggrid({"columnDefs": cols, "rowData": [], "rowHeight": 54, "headerHeight": 42, "pagination": True, "paginationPageSize": 25,
                      "defaultColDef": {"sortable": True, "resizable": True}, "suppressCellFocus": True},
                     theme="quartz").classes("w-full").style("height: 760px")
    grid.on("cellClicked", lambda e: ui.navigate.to(f"/player/{e.args['data']['k']}"))
    count = ui.label().classes("small")

    def refresh():
        d = prof
        if season.value != "All":
            p, c, s = seasons[season.value]
            d = d[(d.provider == p) & (d.competition_id == c) & (d.season_id == s)]
        if role.value != "All":
            d = d[d.role == role.value]
        d = d[d.minutes >= (minutes.value or 0)]
        lo, hi = age_lo.value or 15, age_hi.value or 45
        if lo > 15 or hi < 45:
            d = d[d.age.between(lo, hi)]
        t = (search.value or "").lower()
        if t:
            d = d[d.player_name.str.lower().str.contains(t, regex=False) | d.display_name.str.lower().str.contains(t, regex=False)
                  | d.team_name.str.lower().str.contains(t, regex=False)]
        top = d.vaep_p90.max() if len(d) else 1
        d = d.assign(k=[key(r) for r in d.itertuples()], comp=d.competition_name + " " + d.season_name,
                     vaep_pct=(d.vaep_p90.clip(lower=0) / top * 100).round() if top > 0 else 0)
        d = d.assign(age=d.age.astype("Int64").astype(object).where(d.age.notna(), None), minutes=d.minutes.round().astype(int),
                     xg=d.xg.round(1), xt_p90=d.xt_p90.round(2), vaep_p90=d.vaep_p90.round(2))
        grid.options["rowData"] = d[["display_name", "team_name", "comp", "role", "age", "minutes", "goals", "assists", "xg", "xt_p90",
                                     "vaep_p90", "vaep_pct", "k"]].to_dict("records")
        grid.update()
        count.set_text(f"{len(d)} player-seasons. VAEP/90 bar is relative to the best player shown.")

    for c in (season, role, minutes, age_lo, age_hi, search):
        c.on_value_change(refresh)
    refresh()
    footer()


# ---------------------------------------------------------------- profile
@ui.page("/player/{provider}/{comp}/{season}/{pid}")
def player(provider: str, comp: int, season: int, pid: int):
    k = f"{provider}/{comp}/{season}/{pid}"
    dark = shell("Players")
    try:
        prof, pct, shots, acts = report.load_player(CON.cursor(), provider, comp, season, pid)
    except IndexError:
        ui.label("Player-season not found.")
        return
    _, sub = report.header(prof)
    ui.html('<a href="/" class="small" style="text-decoration:none">\u2190 All players</a>', sanitize=False)
    with ui.card().classes("w-full"):
        with ui.row().classes("items-center justify-between w-full"):
            with ui.column().classes("gap-1"):
                with ui.row().classes("items-center gap-3"):
                    ui.label(prof.display_name).classes("h1")
                    pill(prof.role)
                if prof.player_name != prof.display_name:
                    ui.label(prof.player_name).classes("muted -mt-1")
                ui.label(sub.split(" \u00b7 ", 1)[1]).classes("muted")
            with ui.row():
                ui.button("Download report", icon="picture_as_pdf", on_click=lambda: ui.download(f"/report/{k}.pdf")).props("unelevated")
                ui.button("Compare", icon="compare_arrows", on_click=lambda: ui.navigate.to(f"/compare?a={k}")).props("outline")
    with ui.row().classes("w-full no-wrap gap-3"):
        for label, val in [("Goals", int(prof.goals)), ("Assists", int(prof.assists)), ("xG", f"{prof.xg:.1f}"),
                           ("xT / 90", f"{prof.xt_p90:.2f}"), ("VAEP / 90", f"{prof.vaep_p90:.2f}"), ("Minutes", int(prof.minutes))]:
            kpi(label, val)
    with ui.tabs().props("dense align=left no-caps indicator-color=primary active-color=primary").classes("w-full") as tabs:
        t_over, t_sim, t_val, t_rep = (ui.tab(n) for n in ("Overview", "Similar players", "Value map", "Report"))
    with ui.tab_panels(tabs, value=t_over).classes("w-full"):
        with ui.tab_panel(t_over):
            if len(pct):
                good, bad = report.strengths(pct)
                with ui.row().classes("items-center gap-2 mb-3"):
                    ui.label("Strengths").classes("h2")
                    [ui.chip(t, color="green-1" if not dark else "green-10").props("text-color=green-9" if not dark else "text-color=green-2") for t in good]
                    ui.label("Weaknesses").classes("h2 ml-4")
                    [ui.chip(t, color="red-1" if not dark else "red-10").props("text-color=red-9" if not dark else "text-color=red-2") for t in bad]
            with ui.grid(columns=2).classes("w-full gap-4"):
                with ui.card():
                    card_head("Percentile profile", f"vs {int(pct.peer_count.min())}+ {prof.role} players, same provider and competition-season"
                              + (" \u26a0 small peer group: percentiles are unreliable" if pct.peer_count.min() < 10 else "") if len(pct)
                              else "No percentile profile for goalkeepers in this version.")
                    if len(pct):
                        ui.echart(plots.pizza_option(pct, dark)).classes("w-full").style("height: 470px")
                        with ui.row().classes("gap-4 justify-center w-full"):
                            for g, c in plots.PALETTE.items():
                                ui.html(f'<span style="color:{c}">\u25cf</span> <span class="small">{g}</span>', sanitize=False)
                with ui.card():
                    card_head("Shots", f"{int(shots.is_goal.sum())} goals from {len(shots)} shots, penalties excluded, sized by xG")
                    svg(lambda: plots.shot_map_xg(shots, ""))
        with ui.tab_panel(t_sim):
            with ui.card().classes("w-full"):
                card_head("Similar players", "Cosine similarity on the per-90 profile, same provider and role")
                sim_box = ui.column().classes("w-full gap-0")

                def sims(all_seasons):
                    sim_box.clear()
                    if prof.role == "GK":
                        return
                    s = report.similar_players(CON.cursor(), provider, comp, season, pid, n=12, all_seasons=all_seasons)
                    with sim_box:
                        for r in s.itertuples():
                            with ui.link(target=f"/player/{provider}/{r.competition_id}/{r.season_id}/{r.player_id}").classes("row w-full"):
                                with ui.row().classes("items-center justify-between w-full no-wrap"):
                                    with ui.column().classes("gap-0 grow"):
                                        ui.label(r.display_name).classes("font-bold")
                                        ui.label(f"{r.team_name} \u00b7 {r.competition_name} {r.season_name}").classes("small")
                                    ui.html(f'<span class="bar" style="width:120px"><i style="width:{max(r.similarity, 0) * 100:.0f}%"></i></span>', sanitize=False)
                                    ui.label(f"{r.similarity:.2f}").classes("w-10 text-right")

                ui.toggle({False: "Same competition-season", True: f"All {provider} seasons"}, value=False,
                          on_change=lambda e: sims(e.value)).props("no-caps unelevated dense color=grey-3 text-color=grey-8 toggle-color=primary")
                sims(False)
        with ui.tab_panel(t_val):
            with ui.card().classes("w-full"):
                card_head("Where the value comes from", "Summed VAEP by action start zone (attacking left to right). Blue adds value, red loses it.")
                with ui.column().classes("w-full items-center"):
                    with ui.element("div").style("width: 760px; max-width: 100%"):
                        svg(lambda: plots.vaep_zone_heatmap(acts, ""))
        with ui.tab_panel(t_rep):
            with ui.card().classes("w-full"):
                card_head("One-page report", "A4 PDF: percentile profile, shots, VAEP map, strengths and weaknesses, caveats.")
                ui.button("Download PDF", icon="picture_as_pdf", on_click=lambda: ui.download(f"/report/{k}.pdf")).props("unelevated").classes("w-48")
    footer()


# ---------------------------------------------------------------- compare
@ui.page("/compare")
def compare(a: str = "", b: str = ""):
    dark = shell("Compare", "Compare two players", "Percentiles are relative to each player's own peer group (role, provider, competition-season).")
    rows = q("select * from player_season_profile where role != 'GK' order by display_name")
    opts = {key(r): f"{r.display_name} \u00b7 {r.competition_name} {r.season_name} ({r.role})" for r in rows.itertuples()}
    with ui.row().classes("gap-4"):
        sa = ui.select(opts, value=a or None, label="Player A", with_input=True).props("outlined dense").classes("w-96")
        sb = ui.select(opts, value=b or None, label="Player B", with_input=True).props("outlined dense").classes("w-96")
    out = ui.column().classes("w-full")

    def draw():
        out.clear()
        if not (sa.value and sb.value):
            with out:
                ui.label("Pick two players.").classes("muted")
            return
        pa, pb = report.load_player(CON.cursor(), *parse(sa.value)), report.load_player(CON.cursor(), *parse(sb.value))
        na, nb = pa[0].display_name, pb[0].display_name
        with out:
            if pa[0].provider != pb[0].provider:
                ui.label("Different providers: percentiles are relative to each player's own peer group; never read VAEP across providers.").classes("text-orange-8")
            with ui.row().classes("w-full no-wrap gap-4 items-start"):
                with ui.card().classes("w-1/2"):
                    card_head(f"{na} vs {nb}", "Percentile in each player's own peer group")
                    ui.echart(plots.compare_option(pa[1], pb[1], (na, nb), dark)).classes("w-full").style("height: 560px")
                with ui.card().classes("w-1/2"):
                    card_head("Per 90")
                    ui.table(columns=[{"name": "m", "label": "Metric", "field": "m", "align": "left"},
                                      {"name": "a", "label": na, "field": "a", "align": "right"}, {"name": "b", "label": nb, "field": "b", "align": "right"}],
                             rows=[{"m": plots.LABELS[m], "a": f"{pa[0][m]:.2f}", "b": f"{pb[0][m]:.2f}"} for m in plots.LABELS]).props("flat dense").classes("w-full bg-transparent")

    sa.on_value_change(draw)
    sb.on_value_change(draw)
    draw()
    footer()


# ---------------------------------------------------------------- recruitment
@ui.page("/recruit")
def recruit_page():
    dark = shell("Recruitment", "Recruitment search", "Pick a team and a role. The app finds its weakest areas and ranks players from other teams who would fix them. "
                 "Fit = mean percentile on the chosen needs. No prices, contracts or nationality in the data.")
    teams = q("select distinct provider, competition_id, season_id, team_id, team_name, competition_name, season_name from player_season_profile order by team_name")
    topts = {f"{r.provider}/{r.competition_id}/{r.season_id}/{r.team_id}": f"{r.team_name} \u00b7 {r.competition_name} {r.season_name}" for r in teams.itertuples()}
    first = next(k for k, v in topts.items() if v.startswith("FC Barcelona") and "Spanish" in v)
    with ui.card().classes("w-full gap-3"):
        with ui.row().classes("items-center gap-5"):
            team = ui.select(topts, value=first, label="Team", with_input=True).props("outlined dense").classes("w-96")
            role = ui.toggle(["DEF", "MID", "FWD"], value="DEF").props("no-caps unelevated dense color=grey-3 text-color=grey-8 toggle-color=primary")
        with ui.row().classes("items-center gap-5"):
            minutes = ui.number("Min. minutes", value=900, min=0, step=100).props("outlined dense").classes("w-32")
            age_lo = ui.number("Age from", value=15, min=15, max=45).props("outlined dense").classes("w-28")
            age_hi = ui.number("to", value=45, min=15, max=45).props("outlined dense").classes("w-24")
            ctype = ui.toggle({None: "Any competition", "league": "Leagues", "tournament": "Tournaments"}, value=None).props("no-caps unelevated dense color=grey-3 text-color=grey-8 toggle-color=primary")
            scope = ui.toggle({"season": "Same competition-season", "provider": "All seasons"}, value="season").props("no-caps unelevated dense color=grey-3 text-color=grey-8 toggle-color=primary")
            own = ui.checkbox("Exclude own team", value=True)
    with ui.card().classes("w-full"):
        card_head("Team needs", "The team's percentile per metric in this role (minutes-weighted). Click metrics to choose which needs to fix.")
        with ui.row().classes("w-full no-wrap items-center gap-6"):
            chart_box = ui.column().classes("w-1/2")
            chips_box = ui.row().classes("w-1/2 gap-2")
    cand = ui.card().classes("w-full")
    state = {"needs": None, "selected": set(), "df": None}

    def current():
        p, c, s, t = parse(team.value)
        return p, c, s, t

    def draw_needs():
        chart_box.clear()
        chips_box.clear()
        with chart_box:
            ui.echart(plots.needs_option(state["needs"], state["selected"], dark)).classes("w-full").style("height: 300px")
        with chips_box:
            for r in state["needs"].head(10).itertuples():
                ui.chip(f"{plots.LABELS[r.metric]} {r.team_pct:.0f}", selectable=True, selected=r.metric in state["selected"],
                        on_selection_change=lambda e, m=r.metric: toggle_need(m, e.selection)).props("outline" if r.metric not in state["selected"] else "")

    def toggle_need(m, on):
        if on == (m in state["selected"]):
            return
        state["selected"].add(m) if on else state["selected"].discard(m)
        draw_needs()
        refresh()

    def rebuild_needs(*_):
        p, c, s, t = current()
        tn, default = recruit.team_needs(CON.cursor(), p, c, s, t, role.value)
        state["needs"], state["selected"] = tn, set(default)
        if not len(tn):
            chart_box.clear()
            chips_box.clear()
            with chart_box:
                ui.label("No players with this role above the minutes threshold for this team.").classes("muted")
            cand.clear()
            return
        draw_needs()
        refresh()

    def refresh(*_):
        p, c, s, t = current()
        cand.clear()
        needs = {m: 1 for m in state["selected"]}
        with cand:
            if not needs:
                ui.label("Select at least one need.").classes("muted")
                return
            df, base = recruit.rank_candidates(CON.cursor(), p, c, s, t, role.value, needs, min_minutes=minutes.value or 0,
                                               age=(age_lo.value or 15, age_hi.value or 45), scope=scope.value, competition_type=ctype.value,
                                               exclude_own=own.value, limit=50)
            state["df"] = df
            with ui.row().classes("items-center justify-between w-full"):
                with ui.column().classes("gap-0"):
                    ui.label(f"{len(df)} candidates").classes("h2")
                    ui.label(f"'vs team' = fit minus the team's top-3 players in this role ({base:.0f}). Percentiles are within each candidate's own peer group.").classes("small")
                ui.button("Export CSV", icon="download", on_click=lambda: ui.download.content(state["df"].to_csv(index=False), "recruitment_shortlist.csv")).props("outline dense")
            need_cols = [{"headerName": plots.LABELS[m], "field": f"pct_{m}", "width": 125, "type": "rightAligned"} for m in needs]
            cols = [
                {"headerName": "Candidate", "field": "display_name", "pinned": "left", "width": 240,
                 ":cellRenderer": "p => `<div style='line-height:1.25;padding:6px 0'><b>${p.value}</b><div class='sub'>${p.data.team_name}</div></div>`"},
                {"headerName": "Competition", "field": "comp", "width": 280},
                {"headerName": "Age", "field": "age", "width": 80, ":valueFormatter": "p => p.value ?? '\u2013'", "type": "rightAligned"},
                {"headerName": "Min", "field": "minutes", "width": 85, "type": "rightAligned"},
                {"headerName": "Fit", "field": "fit", "width": 190, "sort": "desc",
                 ":cellRenderer": "p => `<span class='bar'><i style='width:${p.value}%'></i></span> <span style='margin-left:8px'>${p.value}</span>`"},
                {"headerName": "vs team", "field": "upgrade", "width": 95, "type": "rightAligned",
                 ":valueFormatter": "p => (p.value > 0 ? '+' : '') + p.value"},
                {"headerName": "Overall", "field": "quality", "width": 95, "type": "rightAligned"}, *need_cols]
            rows = df.assign(k=[key(r) for r in df.itertuples()], comp=df.competition_name + " " + df.season_name,
                             minutes=df.minutes.round().astype(int), age=df.age.astype("Int64").astype(object).where(df.age.notna(), None),
                             fit=df.fit.round(0).astype(int), upgrade=df.upgrade.round(0).astype(int), quality=df.quality.round(0).astype(int))
            for m in needs:
                rows[f"pct_{m}"] = df[f"pct_{m}"].round(0).astype(int)
            grid = ui.aggrid({"columnDefs": cols, "rowData": rows.to_dict("records"), "rowHeight": 54, "headerHeight": 42, "pagination": True,
                              "paginationPageSize": 20, "defaultColDef": {"sortable": True, "resizable": True}, "suppressCellFocus": True},
                             theme="quartz").classes("w-full").style("height: 640px")
            grid.on("cellClicked", lambda e: ui.navigate.to(f"/player/{e.args['data']['k']}"))

    for c in (team, role):
        c.on_value_change(rebuild_needs)
    for c in (minutes, age_lo, age_hi, ctype, scope, own):
        c.on_value_change(refresh)
    rebuild_needs()
    footer()


@app.get("/report/{provider}/{comp}/{season}/{pid}.pdf")
def report_pdf(provider: str, comp: int, season: int, pid: int):
    prof, pct, shots, acts = report.load_player(CON.cursor(), provider, comp, season, pid)
    fig = report.player_report(prof, pct, shots, acts)
    path = Path(tempfile.mkdtemp()) / f"report_{pid}"
    report.save_report(fig, str(path))
    plt.close(fig)
    return FileResponse(f"{path}.pdf", media_type="application/pdf", filename=f"{prof.display_name}.pdf")


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(title="scout.", port=8080, reload=False, show=False, storage_secret="local-dev-only")
