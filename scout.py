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


def shell(title):
    ui.colors(primary="#1b3a57")
    dark = ui.dark_mode()
    with ui.header().classes("items-center justify-between bg-primary"):
        with ui.row().classes("items-center gap-6"):
            ui.link("Scouting", "/").classes("text-white text-xl font-bold no-underline")
            ui.link("Compare", "/compare").classes("text-white no-underline")
        ui.switch("Dark", on_change=lambda e: dark.set_value(e.value)).props("color=white dense").classes("text-white")
    ui.label(title).classes("text-2xl font-bold mt-4")


def footer():
    ui.label(CAVEATS).classes("text-xs text-grey-7 mt-8")


@ui.page("/")
def home():
    shell("Player search")
    prof = q("select * from player_season_profile")
    seasons = {f"{r.competition_name} {r.season_name} ({r.provider})": (r.provider, r.competition_id, r.season_id)
               for r in prof[["provider", "competition_id", "season_id", "competition_name", "season_name"]].drop_duplicates().itertuples()}
    opts = {"All": "All", **{k: k for k in sorted(seasons)}}
    with ui.row().classes("items-end gap-4 w-full"):
        season = ui.select(opts, value="All", label="Competition-season").classes("w-72")
        role = ui.select(["All", "FWD", "MID", "DEF", "GK"], value="All", label="Role").classes("w-28")
        minutes = ui.number("Min. minutes", value=0, min=0, step=100).classes("w-32")
        age = ui.range(min=15, max=45, value={"min": 15, "max": 45}).props("label-always").classes("w-48")
        ui.label("Age (Wyscout only)").classes("text-xs text-grey-7")
        search = ui.input("Name or team").classes("w-56")

    cols = [
        {"name": "player_name", "label": "Player", "field": "player_name", "sortable": True, "align": "left"},
        {"name": "team_name", "label": "Team", "field": "team_name", "sortable": True, "align": "left"},
        {"name": "comp", "label": "Competition", "field": "comp", "sortable": True, "align": "left"},
        {"name": "role", "label": "Role", "field": "role", "sortable": True},
        {"name": "age", "label": "Age", "field": "age", "sortable": True},
        {"name": "minutes", "label": "Min", "field": "minutes", "sortable": True},
        {"name": "goals", "label": "Goals", "field": "goals", "sortable": True},
        {"name": "assists", "label": "Ast", "field": "assists", "sortable": True},
        {"name": "xg", "label": "xG", "field": "xg", "sortable": True},
        {"name": "xt_p90", "label": "xT/90", "field": "xt_p90", "sortable": True},
        {"name": "vaep_p90", "label": "VAEP/90", "field": "vaep_p90", "sortable": True},
    ]
    table = ui.table(columns=cols, rows=[], row_key="k", pagination={"rowsPerPage": 25, "sortBy": "vaep_p90", "descending": True}).classes("w-full mt-2")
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
        a = age.value
        if a["min"] > 15 or a["max"] < 45:
            d = d[d.age.between(a["min"], a["max"])]
        t = (search.value or "").lower()
        if t:
            d = d[d.player_name.str.lower().str.contains(t, regex=False) | d.team_name.str.lower().str.contains(t, regex=False)]
        d = d.assign(k=[key(r) for r in d.itertuples()], comp=d.competition_name + " " + d.season_name)
        d = d.assign(age=d.age.astype("Int64").astype(object).where(d.age.notna(), None), minutes=d.minutes.round().astype(int),
                     xg=d.xg.round(1), xt_p90=d.xt_p90.round(2), vaep_p90=d.vaep_p90.round(2))
        table.rows = d[[c["field"] for c in cols] + ["k"]].to_dict("records")
        count.set_text(f"{len(d)} player-seasons")

    for c in (season, role, minutes, age, search):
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
    shell("Player profile")
    try:
        prof, pct, shots, acts = player_pages(k)
    except IndexError:
        ui.label("Player-season not found.")
        return
    name, sub = report.header(prof)
    with ui.card().classes("w-full"):
        with ui.row().classes("items-center justify-between w-full"):
            with ui.column().classes("gap-0"):
                ui.label(name).classes("text-3xl font-bold")
                ui.label(sub).classes("text-grey-7")
            with ui.row():
                ui.button("Download report (PDF)", icon="download", on_click=lambda: ui.download(f"/report/{k}.pdf"))
                ui.button("Compare with…", icon="compare_arrows", on_click=lambda: ui.navigate.to(f"/compare?a={k}")).props("outline")
    with ui.row().classes("w-full gap-4 mt-2"):
        for label, val in [("Goals", int(prof.goals)), ("Assists", int(prof.assists)), ("xG", f"{prof.xg:.1f}"),
                           ("xT / 90", f"{prof.xt_p90:.2f}"), ("VAEP / 90", f"{prof.vaep_p90:.2f}")]:
            with ui.card().classes("items-center px-6"):
                ui.label(str(val)).classes("text-2xl font-bold")
                ui.label(label).classes("text-xs text-grey-7")
    if len(pct):
        good, bad = report.strengths(pct)
        with ui.row().classes("items-center gap-2 mt-2"):
            ui.label("Strengths").classes("font-bold")
            [ui.chip(t, color="green-2").props("text-color=green-10") for t in good]
            ui.label("Weaknesses").classes("font-bold ml-4")
            [ui.chip(t, color="red-2").props("text-color=red-10") for t in bad]
    else:
        ui.label("No percentile profile for goalkeepers in this version.").classes("text-grey-7")
    with ui.row().classes("w-full no-wrap gap-4 mt-2 items-start"):
        with ui.card().classes("w-1/2"):
            if len(pct):
                img(plots.pizza(pct, "Percentile profile", f"vs {int(pct.peer_count.min())}+ {prof.role} peers, same provider and competition-season"))
        with ui.column().classes("w-1/2"):
            with ui.card().classes("w-full"):
                img(plots.shot_map_xg(shots, f"Shots ({int(shots.is_goal.sum())} goals / {len(shots)}, no pens)"))
            with ui.card().classes("w-full"):
                img(plots.vaep_zone_heatmap(acts, "Summed VAEP by zone"))

    ui.label("Similar players").classes("text-xl font-bold mt-4")
    sim_box = ui.column().classes("w-full")

    def sims(all_seasons):
        sim_box.clear()
        if prof.role == "GK":
            return
        s = report.similar_players(CON.cursor(), provider, comp, season, pid, all_seasons=all_seasons)
        with sim_box:
            with ui.grid(columns=2).classes("w-full"):
                for r in s.itertuples():
                    ui.link(f"{r.player_name} · {r.team_name} · {r.competition_name} {r.season_name}  ({r.similarity:.2f})",
                            f"/player/{provider}/{r.competition_id}/{r.season_id}/{r.player_id}")

    ui.toggle({False: "Same competition-season", True: f"All {provider} seasons"}, value=False, on_change=lambda e: sims(e.value))
    sims(False)
    footer()


@ui.page("/compare")
def compare(a: str = "", b: str = ""):
    shell("Compare two players")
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
        na, nb = pa[0].player_name.split()[-1], pb[0].player_name.split()[-1]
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
