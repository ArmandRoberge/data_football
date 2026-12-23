# football-data

Personal football analytics project: StatsBomb open data -> Parquet -> DuckDB, modelled with dbt.

## Quickstart
Requires [uv](https://docs.astral.sh/uv/) (it installs Python 3.12 itself). Needs internet on first ingest.

```
uv sync
uv run python ingest.py                          # ~12 min: StatsBomb + Wyscout -> data/raw/<provider>/*.parquet
cd dbt && uv run dbt build --profiles-dir .      # builds ../football.duckdb and runs all tests (model columns still null)
cd .. && uv run python train_xg.py               # xG -> data/models/xg.parquet, reports/xg_*
uv run python train_xt.py                        # expected threat -> data/models/xt.parquet
uv run python vaep_data.py && uv run python train_vaep.py   # VAEP -> data/models/vaep.parquet, reports/vaep_*
cd dbt && uv run dbt build --profiles-dir .      # second build fills xg_model, xt_value, vaep_value
```
VAEP scales differ by provider (its 10-action horizon covers less game time in StatsBomb): compare players within one provider only.

`--profiles-dir .` keeps dbt from picking up a `DBT_PROFILES_DIR` set elsewhere. Competitions are listed in `config.yml`; `ingest.py --dry-run` lists the games.

Every shot with context:
```sql
select s.provider, g.home_team_name || ' v ' || g.away_team_name as game, t.team_name, p.player_name,
       s.minute, s.x, s.y, s.bodypart_name, s.previous_action_type, s.statsbomb_xg, s.is_goal
from fct_shots s
join dim_games g using (provider, game_id)
join dim_teams t using (provider, team_id)
join dim_players p using (provider, player_id);
```
Run it with `uv run python -c "import duckdb; print(duckdb.connect('football.duckdb').sql('...'))"` or any DuckDB client on `football.duckdb`.

Own xG vs StatsBomb xG per player (StatsBomb shots, no penalties):
```sql
select p.player_name, count(*) as shots, sum(s.is_goal::int) as goals,
       round(sum(s.xg_model), 2) as xg_model, round(sum(s.statsbomb_xg), 2) as statsbomb_xg
from fct_shots s join dim_players p using (provider, player_id)
where s.provider = 'statsbomb' and s.xg_model is not null
group by all order by shots desc;
```
Figures: `uv run python plots.py` writes the shot maps and the xG scatter to `reports/`.

Scouting app (NiceGUI, local only until the data licences allow redistribution): `uv run python scout.py`, then open http://localhost:8080. Pages: player search, player profile (percentile pizza, shot map, VAEP heatmap, similar players, PDF report), compare two players. Stop it before `dbt build` (DuckDB allows one writer). One-page reports for a few players: `uv run python report.py` (writes to `renders/`).
Recruitment search (`/recruit`, logic in `recruit.py`, self-check `uv run python recruit.py`): pick a team and role, tick its weakest areas, get ranked candidates from other teams (fit = mean percentile on the needs). No prices or contracts in the data; see docs/PLAN_RECRUIT.md.
Caveats: historical data only (Wyscout 2016-18, StatsBomb 2023-24); role is derived from action positions; age exists for Wyscout only; defensive VAEP is noisy; VAEP is never compared across providers.

Rankings dashboard in dbt Charts (optional, local only; install once with `uv tool install dbt-charts`): `dct --no-send-anonymous-usage-stats serve` or `... render charts/rankings.yml --format png`. It reads `football.duckdb` through `dbt_charts.yml`; dbt Charts sends anonymous usage stats unless you pass that flag.

Design and build steps: docs/PLAN.md

## Data
Source: [StatsBomb Open Data](https://github.com/statsbomb/open-data), free for research and genuine football-analytics interest.
Terms: [README terms](https://github.com/statsbomb/open-data#terms--conditions) and [LICENSE.pdf](https://github.com/statsbomb/open-data/blob/master/LICENSE.pdf).

Attribution: data provided by StatsBomb. If you publish, share or distribute anything based on it, state StatsBomb as the source and use their logo from the [Media Pack](https://statsbomb.com/media-pack/).

Source: [Wyscout public soccer match event dataset](https://doi.org/10.6084/m9.figshare.c.4415000.v2) (figshare; 2017/18 top-five leagues, Euro 2016, World Cup 2018).
Licence: CC BY 4.0, as stated in the data paper (the figshare records carry no licence field). Attribution: Pappalardo, L., Cintia, P., Rossi, A. et al. A public data set of spatio-temporal match events in soccer competitions. *Sci Data* 6, 236 (2019), [doi:10.1038/s41597-019-0247-7](https://doi.org/10.1038/s41597-019-0247-7). Changes: converted to SPADL and Parquet.

This repo contains no StatsBomb or Wyscout data; `data/` is git-ignored.
