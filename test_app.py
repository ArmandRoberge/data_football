"""Headless check of app.py with Streamlit's AppTest: loads fast, no exceptions, numbers match direct SQL."""
import time

import duckdb
from streamlit.testing.v1 import AppTest

start = time.time()
at = AppTest.from_file("app.py", default_timeout=30).run()
load = time.time() - start
assert not at.exception, at.exception
print(f"Rankings loaded in {load:.1f}s")
assert load < 5, "app took longer than 5 s to load"

# Rankings: default provider/season is the first alphabetical one; compare the top row with SQL
provider, label = at.sidebar.selectbox[0].value, at.sidebar.selectbox[1].value
shown = at.dataframe[0].value
con = duckdb.connect("football.duckdb", read_only=True)
sql = con.execute("""
    select player_name, minutes, xt_p90, vaep_p90 from player_season_ratings
    where provider = ? and competition_name || ' ' || season_name = ? order by vaep_p90 desc limit 1
""", [provider, label]).fetchone()
top = shown.iloc[0]
assert (top.player_name, round(top.minutes, 3)) == (sql[0], round(sql[1], 3)), (top.player_name, sql)
assert abs(top.xt_p90 - sql[2]) < 1e-3 and abs(top.vaep_p90 - sql[3]) < 1e-3
print(f"Rankings top row matches SQL: {top.player_name}, vaep_p90 {top.vaep_p90:.3f}")

# Player page: first player alphabetically for the same season; compare p90 numbers with SQL
at.sidebar.radio[0].set_value("Player").run()
assert not at.exception, at.exception
name = at.selectbox[0].value
shown = at.dataframe[0].value
sql = con.execute("""
    select xt_p90, vaep_p90 from player_season_ratings
    where provider = ? and competition_name || ' ' || season_name = ? and player_name = ?
""", [provider, label, name]).fetchone()
assert abs(shown.loc["xt_p90", "player"] - sql[0]) < 1e-3 and abs(shown.loc["vaep_p90", "player"] - sql[1]) < 1e-3
print(f"Player page matches SQL for {name}")
