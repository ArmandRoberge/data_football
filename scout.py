"""Scouting app (NiceGUI) over football.duckdb, read-only. Local only until data licences allow redistribution.
Run: uv run python scout.py  ->  http://localhost:8080"""
import base64
import io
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


def q(sql, *params):
    return CON.cursor().execute(sql, list(params)).df()


def img(fig, cls="w-full"):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=110, bbox_inches="tight")
    plt.close(fig)
    ui.image("data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()).classes(cls)


def key(r):
    return f"{r.provider}/{r.competition_id}/{r.season_id}/{r.player_id}"


def parse(k):
    p, c, s, i = k.split("/")
    return p, int(c), int(s), int(i)


ROLE_COLOR = {"FWD": "red-5", "MID": "blue-5", "DEF": "green-6", "GK": "amber-8"}


def shell(title=None, subtitle=None):
    ui.colors(primary="#1b3a57")
    ui.add_css(".nicegui-content{max-width:1280px;margin:0 auto;width:100%} body.body--light{background:#f4f6f9} "
               ".q-table tbody tr{cursor:pointer} .q-table tbody tr:hover{background:rgba(27,58,87,.06)} .q-table th{font-weight:700}")
    dark = ui.dark_mode()
    with ui.header().classes("items-center justify-between bg-primary px-6"):
        with ui.row().classes("items-center gap-8"):
            ui.link("\u26bd Scouting", "/").classes("text-white text-lg font-bold no-underline")
            ui.link("Players", "/").classes("text-white no-underline opacity-80")
            ui.link("Compare", "/compare").classes("text-white no-underline opacity-80")
            ui.link("Recruitment", "/recruit").classes("text-white no-underline opacity-80")
        ui.switch("Dark", on_change=lambda e: dark.set_value(e.value)).props("color=white dense").classes("text-white")
    if title:
        ui.label(title).classes("text-3xl font-bold mt-2")
    if subtitle:
        ui.label(subtitle).classes("text-grey-7 -mt-2")


def footer():
    ui.separator().classes("mt-8")
    ui.label(CAVEATS).classes("text-xs text-grey-7")


@ui.page("/")
def home():
    shell("Player scouting", "Percentile profiles, similar players and one-page reports. Pick a competition-season, then click a player.")
    prof = q("select * from player_season_profile")
    seasons = {f"{r.competition_name} {r.season_name} ({r.provider})": (r.provider, r.competition_id, r.season_id)
               for r in prof[["provider", "competition_id", "season_id", "competition_name", "season_name"]].drop_duplicates().itertuples()}
    first = next(k for k in sorted(seasons) if k.startswith("Spanish"))  # VAEP is provider-scaled: default to one competition-season
    with ui.card().classes("w-full"):
        with ui.row().classes("items-center gap-4 w-full no-wrap"):
            search = ui.input(placeholder="Search a player or team").props("outlined dense clearable").classes("grow").props('prepend-icon=search')
            season = ui.select({"All": "All competitions", **{k: k for k in sorted(seasons)}}, value=first, label="Competition-season").props("outlined dense").classes("w-80")
        with ui.row().classes("items-center gap-6"):
            role = ui.toggle(["All", "FWD", "MID", "DEF", "GK"], value="All").props("no-caps unelevated dense")
            minutes = ui.number("Min. minutes", value=0, min=0, step=100).props("outlined dense").classes("w-32")
            age_lo = ui.number("Age from", value=15, min=15, max=45).props("outlined dense").classes("w-28")
            age_hi = ui.number("to", value=45, min=15, max=45).props("outlined dense").classes("w-24")
            ui.label("Age: Wyscout only").classes("text-xs text-grey-7")
    cols = [
        {"name": "player_name", "label": "Player", "field": "player_name", "sortable": True, "align": "left"},
        {"name": "team_name", "label": "Team", "field": "team_name", "sortable": True, "align": "left"},
        {"name": "comp", "label": "Competition", "field": "comp", "sortable": True, "align": "left"},
        {"name": "role", "label": "Role", "field": "role", "sortable": True, "align": "center"},
        {"name": "age", "label": "Age", "field": "age", "sortable": True},
        {"name": "minutes", "label": "Min", "field": "minutes", "sortable": True},
        {"name": "goals", "label": "Goals", "field": "goals", "sortable": True},
        {"name": "assists", "label": "Ast", "field": "assists", "sortable": True},
        {"name": "xg", "label": "xG", "field": "xg", "sortable": True},
        {"name": "xt_p90", "label": "xT/90", "field": "xt_p90", "sortable": True},
        {"name": "vaep_p90", "label": "VAEP/90", "field": "vaep_p90", "sortable": True, "align": "left"},
    ]
    table = ui.table(columns=cols, rows=[], row_key="k", pagination={"rowsPerPage": 20, "sortBy": "vaep_p90", "descending": True}).props("flat bordered dense-header").classes("w-full mt-2")
    table.add_slot("body-cell-player_name", '<q-td :props="props"><b>{{ props.value }}</b></q-td>')
    table.add_slot("body-cell-role", '<q-td :props="props"><q-badge :color="{FWD:\'red-5\',MID:\'blue-5\',DEF:\'green-6\',GK:\'amber-8\'}[props.value]" :label="props.value" /></q-td>')
    table.add_slot("body-cell-age", '<q-td :props="props">{{ props.value ?? "\u2013" }}</q-td>')
    table.add_slot("body-cell-vaep_p90", '''<q-td :props="props"><div class="row items-center no-wrap" style="gap:8px">
        <div style="width:60px;height:8px;background:#e3e8ee;border-radius:4px"><div :style="{width: Math.max(0, Math.min(100, props.row.vaep_pct)) + '%', height:'8px', background:'#1b3a57', borderRadius:'4px'}"></div></div>
        <span>{{ props.value }}</span></div></q-td>''')
    table.on("rowClick", lambda e: ui.navigate.to(f"/player/{e.args[1]['k']}"))
    count = ui.label().classes("text-xs text-grey-7")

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
            d = d[d.player_name.str.lower().str.contains(t, regex=False) | d.team_name.str.lower().str.contains(t, regex=False)]
        top = d.vaep_p90.max() if len(d) else 1
        d = d.assign(k=[key(r) for r in d.itertuples()], comp=d.competition_name + " " + d.season_name,
                     vaep_pct=(d.vaep_p90 / top * 100).round() if top > 0 else 0)
        d = d.assign(age=d.age.astype("Int64").astype(object).where(d.age.notna(), None), minutes=d.minutes.round().astype(int),
                     xg=d.xg.round(1), xt_p90=d.xt_p90.round(2), vaep_p90=d.vaep_p90.round(2))
        table.rows = d[[c["field"] for c in cols] + ["k", "vaep_pct"]].to_dict("records")
        count.set_text(f"{len(d)} player-seasons. Click a column to sort. VAEP/90 bar is relative to the best player shown.")

    for c in (season, role, minutes, age_lo, age_hi, search):
        c.on_value_change(refresh)
    refresh()
    footer()


def player_pages(k):
    p = parse(k)
    prof, pct, shots, acts = report.load_player(CON.cursor(), *p)
    return prof, pct, shots, acts


@ui.page("/player/{provider}/{comp}/{season}/{pid}")
def player(provider: str, comp: int, season: int, pid: int):
    k = f"{provider}/{comp}/{season}/{pid}"
    shell()
    try:
        prof, pct, shots, acts = player_pages(k)
    except IndexError:
        ui.label("Player-season not found.")
        return
    name, sub = report.header(prof)
    ui.link("\u2190 Back to search", "/").classes("text-sm")
    with ui.card().classes("w-full"):
        with ui.row().classes("items-center justify-between w-full"):
            with ui.column().classes("gap-1"):
                with ui.row().classes("items-center gap-3"):
                    ui.label(name).classes("text-3xl font-bold")
                    ui.badge(prof.role, color=ROLE_COLOR[prof.role])
                ui.label(sub).classes("text-grey-7")
            with ui.row():
                ui.button("Download report", icon="picture_as_pdf", on_click=lambda: ui.download(f"/report/{k}.pdf"))
                ui.button("Compare with\u2026", icon="compare_arrows", on_click=lambda: ui.navigate.to(f"/compare?a={k}")).props("outline")
    with ui.row().classes("w-full no-wrap gap-4"):
        for label, val in [("Goals", int(prof.goals)), ("Assists", int(prof.assists)), ("xG", f"{prof.xg:.1f}"),
                           ("xT / 90", f"{prof.xt_p90:.2f}"), ("VAEP / 90", f"{prof.vaep_p90:.2f}"), ("Minutes", int(prof.minutes))]:
            with ui.card().classes("items-center grow py-2"):
                ui.label(str(val)).classes("text-2xl font-bold")
                ui.label(label).classes("text-xs text-grey-7 uppercase")
    if len(pct):
        good, bad = report.strengths(pct)
        with ui.card().classes("w-full"):
            with ui.row().classes("items-center gap-2"):
                ui.label("Strengths").classes("font-bold")
                [ui.chip(t, color="green-2").props("text-color=green-10") for t in good]
                ui.label("Weaknesses").classes("font-bold ml-6")
                [ui.chip(t, color="red-2").props("text-color=red-10") for t in bad]
    with ui.grid(columns=2).classes("w-full gap-4"):
        with ui.card():
            ui.label("Percentile profile").classes("text-lg font-bold")
            if len(pct):
                ui.label(f"vs {int(pct.peer_count.min())}+ {prof.role} players, same provider and competition-season (min. minutes applied)").classes("text-xs text-grey-7")
                img(plots.pizza(pct, "", ""))
            else:
                ui.label("No percentile profile for goalkeepers in this version.").classes("text-grey-7")
        with ui.card():
            ui.label("Shots").classes("text-lg font-bold")
            ui.label(f"{int(shots.is_goal.sum())} goals from {len(shots)} shots, penalties excluded, sized by xG").classes("text-xs text-grey-7")
            img(plots.shot_map_xg(shots, ""), "w-full")
        with ui.card():
            ui.label("Similar players").classes("text-lg font-bold")
            ui.label("Cosine similarity on per-90 profile, same provider and role").classes("text-xs text-grey-7")
            sim_box = ui.column().classes("w-full gap-0")

            def sims(all_seasons):
                sim_box.clear()
                if prof.role == "GK":
                    return
                s = report.similar_players(CON.cursor(), provider, comp, season, pid, all_seasons=all_seasons)
                with sim_box:
                    for r in s.itertuples():
                        with ui.link(target=f"/player/{provider}/{r.competition_id}/{r.season_id}/{r.player_id}").classes("no-underline w-full py-1"):
                            with ui.row().classes("items-center justify-between w-full no-wrap"):
                                with ui.column().classes("gap-0 grow"):
                                    ui.label(r.player_name).classes("font-bold text-primary")
                                    ui.label(f"{r.team_name} \u00b7 {r.competition_name} {r.season_name}").classes("text-xs text-grey-7")
                                ui.linear_progress(value=max(r.similarity, 0), show_value=False, size="8px").props("rounded").classes("w-24")
                                ui.label(f"{r.similarity:.2f}").classes("text-sm w-10 text-right")

            ui.toggle({False: "Same competition-season", True: f"All {provider} seasons"}, value=False, on_change=lambda e: sims(e.value)).props("no-caps unelevated dense")
            sims(False)
        with ui.card():
            ui.label("Where the value comes from").classes("text-lg font-bold")
            ui.label("Summed VAEP by action start zone (attacking left to right)").classes("text-xs text-grey-7")
            img(plots.vaep_zone_heatmap(acts, ""))
    footer()


@ui.page("/compare")
def compare(a: str = "", b: str = ""):
    shell("Compare two players", "Percentiles are relative to each player's own peer group (role, provider, competition-season).")
    rows = q("select * from player_season_profile where role != 'GK' order by player_name")
    opts = {key(r): f"{r.player_name} · {r.competition_name} {r.season_name} ({r.role})" for r in rows.itertuples()}
    out = ui.column().classes("w-full")
    with ui.row().classes("gap-4"):
        sa = ui.select(opts, value=a or None, label="Player A", with_input=True).classes("w-96")
        sb = ui.select(opts, value=b or None, label="Player B", with_input=True).classes("w-96")

    def draw():
        out.clear()
        if not (sa.value and sb.value):
            return
        pa, pb = report.load_player(CON.cursor(), *parse(sa.value)), report.load_player(CON.cursor(), *parse(sb.value))
        na, nb = pa[0].player_name, pb[0].player_name
        with out:
            if pa[0].provider != pb[0].provider:
                ui.label("Different providers: percentiles are relative to each player's own peer group; do not read VAEP across providers.").classes("text-orange-9")
            with ui.row().classes("w-full no-wrap gap-4 items-start"):
                with ui.card().classes("w-1/2"):
                    img(plots.compare_chart(pa[1], pb[1], (na, nb), "percentile in each player's own peer group"))
                with ui.card().classes("w-1/2"):
                    ui.table(columns=[{"name": "m", "label": "Per 90", "field": "m", "align": "left"},
                                      {"name": "a", "label": na, "field": "a"}, {"name": "b", "label": nb, "field": "b"}],
                             rows=[{"m": plots.LABELS[m], "a": f"{pa[0][m]:.2f}", "b": f"{pb[0][m]:.2f}"} for m in plots.LABELS]).classes("w-full")

    sa.on_value_change(draw)
    sb.on_value_change(draw)
    draw()
    footer()


@ui.page("/recruit")
def recruit_page():
    shell("Recruitment search", "Pick a team and role: the app finds its weakest areas and ranks players from other teams who would fix them. "
          "Fit = mean percentile on the chosen needs. No prices, contracts or nationality in the data.")
    teams = q("select distinct provider, competition_id, season_id, team_id, team_name, competition_name, season_name from player_season_profile order by team_name")
    topts = {f"{r.provider}/{r.competition_id}/{r.season_id}/{r.team_id}": f"{r.team_name} \u00b7 {r.competition_name} {r.season_name}" for r in teams.itertuples()}
    first = next(k for k, v in topts.items() if v.startswith("FC Barcelona") and "Spanish" in v)
    with ui.card().classes("w-full"):
        with ui.row().classes("items-center gap-6"):
            team = ui.select(topts, value=first, label="Team", with_input=True).props("outlined dense").classes("w-96")
            role = ui.toggle(["DEF", "MID", "FWD"], value="DEF").props("no-caps unelevated dense")
        needs_box = ui.row().classes("items-center gap-2")
        with ui.row().classes("items-center gap-6"):
            minutes = ui.number("Min. minutes", value=900, min=0, step=100).props("outlined dense").classes("w-32")
            age_lo = ui.number("Age from", value=15, min=15, max=45).props("outlined dense").classes("w-28")
            age_hi = ui.number("to", value=45, min=15, max=45).props("outlined dense").classes("w-24")
            ctype = ui.toggle({None: "Any competition", "league": "Leagues", "tournament": "Tournaments"}, value=None).props("no-caps unelevated dense")
            scope = ui.toggle({"season": "Same competition-season", "provider": "All seasons of this provider"}, value="season").props("no-caps unelevated dense")
            own = ui.checkbox("Exclude own team", value=True)
    gap_label = ui.label().classes("text-xs text-grey-7")
    cols = [{"name": "player_name", "label": "Candidate", "field": "player_name", "align": "left", "sortable": True},
            {"name": "team_name", "label": "Team", "field": "team_name", "align": "left"},
            {"name": "comp", "label": "Competition", "field": "comp", "align": "left"},
            {"name": "age", "label": "Age", "field": "age", "sortable": True}, {"name": "minutes", "label": "Min", "field": "minutes", "sortable": True},
            {"name": "fit", "label": "Fit", "field": "fit", "sortable": True}, {"name": "upgrade", "label": "vs team", "field": "upgrade", "sortable": True},
            {"name": "quality", "label": "Overall", "field": "quality", "sortable": True}]
    table = ui.table(columns=cols, rows=[], row_key="k", pagination={"rowsPerPage": 20}).props("flat bordered dense-header").classes("w-full mt-2")
    table.add_slot("body-cell-player_name", '<q-td :props="props"><b>{{ props.value }}</b></q-td>')
    table.add_slot("body-cell-age", '<q-td :props="props">{{ props.value ?? "\u2013" }}</q-td>')
    table.on("rowClick", lambda e: ui.navigate.to(f"/player/{e.args[1]['k']}"))
    with ui.row().classes("items-center gap-4"):
        note = ui.label().classes("text-xs text-grey-7")
        csv_btn = ui.button("Export CSV", icon="download").props("outline dense")
    state = {"df": None, "checks": {}, "weights": {}}

    def current():
        p, c, s, t = parse(team.value)
        return p, c, s, t

    def rebuild_needs(*_):
        p, c, s, t = current()
        tn, default = recruit.team_needs(CON.cursor(), p, c, s, t, role.value)
        needs_box.clear()
        state["checks"], state["weights"] = {}, {}
        with needs_box:
            ui.label("Needs (team percentile)").classes("font-bold")
            for r in tn.head(8).itertuples():
                state["weights"][r.metric] = 1
                state["checks"][r.metric] = ui.checkbox(f"{plots.LABELS[r.metric]} ({r.team_pct:.0f})", value=r.metric in default, on_change=refresh)
        gap_label.set_text("" if len(tn) else "This team has no players with this role above the minutes threshold.")
        refresh()

    def refresh(*_):
        p, c, s, t = current()
        needs = {m: state["weights"][m] for m, cb in state["checks"].items() if cb.value}
        if not needs:
            table.rows = []
            note.set_text("Tick at least one need.")
            return
        df, base = recruit.rank_candidates(CON.cursor(), p, c, s, t, role.value, needs, min_minutes=minutes.value or 0,
                                           age=(age_lo.value or 15, age_hi.value or 45), scope=scope.value, competition_type=ctype.value,
                                           exclude_own=own.value, limit=50)
        state["df"] = df
        d = df.assign(k=[f"{r.provider}/{r.competition_id}/{r.season_id}/{r.player_id}" for r in df.itertuples()],
                      comp=df.competition_name + " " + df.season_name, minutes=df.minutes.round().astype(int),
                      age=df.age.astype("Int64").astype(object).where(df.age.notna(), None),
                      fit=df.fit.round(0).astype(int), upgrade=df.upgrade.round(0).astype(int), quality=df.quality.round(0).astype(int))
        table.rows = d.to_dict("records")
        note.set_text(f"{len(df)} candidates. Fit = mean percentile on the ticked needs; 'vs team' = fit minus the team's top-3 players in this role "
                      f"({base:.0f}). Percentiles are within each candidate's own peer group; never compare across providers.")

    def export():
        if state["df"] is not None:
            ui.download.content(state["df"].to_csv(index=False), "recruitment_shortlist.csv")

    csv_btn.on_click(export)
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
    return FileResponse(f"{path}.pdf", media_type="application/pdf", filename=f"{prof.player_name}.pdf")


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(title="Scouting", port=8080, reload=False, show=False)
