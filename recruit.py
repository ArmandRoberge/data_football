"""Recruitment search: find a team's weakest areas for a role, then rank candidates who fix them.
Heuristic on percentiles (same provider; each player vs. their own peer group). No prices, contracts or nationality exist in the data."""
import pandas as pd

import report

NOISY = {"vaep_defensive_p90"}  # defensive VAEP is noisy: never a default need


def team_needs(con, provider, comp, season, team_id, role, n=3):
    """Team's minutes-weighted mean percentile per metric for one role. Returns (all metrics, ascending; default needs = n weakest)."""
    d = con.execute("""
        select p.metric, p.metric_group, p.percentile, f.minutes
        from player_season_percentiles p
        join player_season_profile f using (provider, competition_id, season_id, player_id)
        where p.provider = ? and p.competition_id = ? and p.season_id = ? and f.team_id = ? and p.role = ?
    """, [provider, comp, season, team_id, role]).df()
    if d.empty:
        return d, []
    t = (d.assign(w=d.percentile * d.minutes).groupby(["metric", "metric_group"])
         .agg(w=("w", "sum"), m=("minutes", "sum"), players=("minutes", "size")).reset_index())
    t["team_pct"] = t.w / t.m
    t = t.drop(columns=["w", "m"]).sort_values("team_pct").reset_index(drop=True)
    return t, list(t[~t.metric.isin(NOISY)].metric.head(n))


def rank_candidates(con, provider, comp, season, team_id, role, needs, min_minutes=0, age=(15, 45), scope="season",
                    competition_type=None, exclude_own=True, limit=20, starters=3):
    """needs: {metric: weight}. fit = weighted mean percentile on the needs; upgrade = fit - team's top-minutes players' fit;
    quality = mean percentile over all metrics. scope: 'season' (same competition-season) or 'provider' (all its seasons)."""
    w = pd.Series(needs, dtype=float)
    where = "p.provider = ? and p.role = ?"
    params = [provider, role]
    if scope == "season":
        where += " and p.competition_id = ? and p.season_id = ?"
        params += [comp, season]
    pct = con.execute(f"""
        select p.competition_id, p.season_id, p.player_id, p.metric, p.percentile
        from player_season_percentiles p where {where}""", params).df()
    wide = pct.pivot(index=["competition_id", "season_id", "player_id"], columns="metric", values="percentile")
    fit = (wide[w.index] * w).sum(axis=1) / w.sum()
    info = con.execute("select * from player_season_profile where provider = ? and role = ?", [provider, role]).df()
    df = info.merge(fit.rename("fit").reset_index(), on=["competition_id", "season_id", "player_id"])
    df = df.merge(wide[w.index].add_prefix("pct_").reset_index(), on=["competition_id", "season_id", "player_id"])  # the need percentiles: "why this player"
    df["quality"] = df.merge(wide.mean(axis=1).rename("q").reset_index(), on=["competition_id", "season_id", "player_id"]).q.values
    own = df[(df.team_id == team_id) & (df.competition_id == comp) & (df.season_id == season)].nlargest(starters, "minutes")
    base = own.fit.mean() if len(own) else float("nan")
    df["upgrade"] = df.fit - base
    df = df[df.minutes >= min_minutes]
    if age != (15, 45):  # age exists for Wyscout only: nulls drop out only when the filter is used
        df = df[df.age.between(*age)]
    if competition_type:
        df = df[df.competition_type == competition_type]
    if exclude_own:
        df = df[df.team_id != team_id]
    cols = ["player_name", "display_name", "team_name", "competition_name", "season_name", "age", "minutes", "fit", "upgrade", "quality", *("pct_" + w.index),
            "provider", "competition_id", "season_id", "player_id"]
    return df.sort_values("fit", ascending=False).head(limit)[cols].reset_index(drop=True), base


if __name__ == "__main__":
    con = report.connect()
    prov, comp, season, team = con.execute("""select f.provider, f.competition_id, f.season_id, f.team_id from player_season_profile f
        where f.team_name = 'FC Barcelona' and f.competition_name like 'Spanish%' limit 1""").fetchone()
    for role in ["DEF", "MID"]:
        t, needs = team_needs(con, prov, comp, season, team, role)
        print(f"\nBarcelona {role}: weakest metrics\n", t.head(5).round(1).to_string(index=False))
        r, base = rank_candidates(con, prov, comp, season, team, role, {m: 1 for m in needs}, min_minutes=1500, age=(18, 27))
        print(f"needs {needs}; team starters' fit {base:.1f}\n", r.drop(columns=["provider", "competition_id", "season_id", "player_id", *["pct_" + m for m in needs]]).head(8).round(1).to_string(index=False))
        assert len(r) and (r.team_name != "FC Barcelona").all() and (r.age.between(18, 27)).all() and (r.minutes >= 1500).all()
        # hand check of the top candidate's fit from SQL
        top = r.iloc[0]
        v = con.execute(f"select avg(percentile) from player_season_percentiles where provider=? and competition_id=? and season_id=? and player_id=? and metric in ({','.join('?' * len(needs))})",
                        [prov, int(top.competition_id), int(top.season_id), int(top.player_id)] + needs).fetchone()[0]
        assert abs(v - top.fit) < 1e-6, (v, top.fit)
    print("\nself-check ok")
