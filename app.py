"""Local Streamlit app over football.duckdb (read-only). Local only until data licences allow redistribution."""
import duckdb
import pandas as pd
import streamlit as st

import plots

METRICS = ["xt_p90", "vaep_offensive_p90", "vaep_defensive_p90", "vaep_p90"]


@st.cache_resource
def con():
    return duckdb.connect("football.duckdb", read_only=True)


@st.cache_data
def q(sql, *params):
    return con().execute(sql, list(params)).df()


st.set_page_config(page_title="Football ratings", layout="wide")
page = st.sidebar.radio("Page", ["Rankings", "Player"])
st.sidebar.caption("VAEP scales differ by provider: compare players within one provider and competition-season.")

ratings = q("select * from player_season_ratings")
provider = st.sidebar.selectbox("Provider", sorted(ratings.provider.unique()))
seasons = ratings[ratings.provider == provider][["competition_id", "season_id", "competition_name", "season_name"]].drop_duplicates()
labels = {f"{r.competition_name} {r.season_name}": (r.competition_id, r.season_id) for r in seasons.itertuples()}
label = st.sidebar.selectbox("Competition-season", sorted(labels))
comp, season = labels[label]
pool = ratings[(ratings.provider == provider) & (ratings.competition_id == comp) & (ratings.season_id == season)]

if page == "Rankings":
    st.title(f"Rankings: {label} ({provider})")
    lo, hi = int(pool.minutes.min()), int(pool.minutes.max())
    min_minutes = st.slider("Minimum minutes", lo, hi, lo)
    cols = ["player_name", "minutes", "actions"] + METRICS
    table = pool[pool.minutes >= min_minutes].sort_values("vaep_p90", ascending=False)[cols].reset_index(drop=True)
    st.caption("Non-penalty, per 90. Defensive VAEP is noisy: treat as indicative.")
    st.dataframe(table.round(3), width="stretch")
else:
    st.title(f"Player: {label} ({provider})")
    name = st.selectbox("Player", sorted(pool.player_name.unique()))
    row = pool[pool.player_name == name].iloc[0]
    compare = {m: {"player": row[m], "median": pool[m].median()} for m in METRICS}
    st.subheader("Per 90 vs competition median (players above the minutes threshold)")
    st.dataframe(pd.DataFrame(compare).T.round(3), width="stretch")
    st.caption(f"{int(row.minutes)} minutes, {int(row.actions)} actions")

    left, right = st.columns(2)
    shots = q("""
        select s.x, s.y, s.is_goal, s.xg_model from fct_shots s join dim_games g using (provider, game_id)
        where s.provider = ? and g.competition_id = ? and g.season_id = ? and s.player_id = ? and s.xg_model is not null
    """, provider, int(comp), int(season), int(row.player_id))
    left.pyplot(plots.shot_map_xg(shots, f"{name}: shots sized by xg_model ({int(shots.is_goal.sum())} goals, {len(shots)} shots, no penalties)"))
    acts = q("""
        select a.start_x, a.start_y, v.vaep_value from fct_action_values v
        join fct_actions a using (provider, game_id, action_id) join dim_games g using (provider, game_id)
        where v.provider = ? and g.competition_id = ? and g.season_id = ? and v.player_id = ? and v.vaep_value is not null
    """, provider, int(comp), int(season), int(row.player_id))
    right.pyplot(plots.vaep_zone_heatmap(acts, f"{name}: summed VAEP by action start zone"))
