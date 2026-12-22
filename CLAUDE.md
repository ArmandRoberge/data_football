# football-data
Personal football analytics project. Plan: docs/PLAN.md. Work one build step at a time.

## Stack
uv, socceraction, pandas/pyarrow, pyyaml, DuckDB, dbt-core + dbt-duckdb. Nothing else without asking.

## Rules
- Smallest change that passes the step's check. No files, layers or abstractions the plan doesn't name.
- Every table carries `provider`. Never commit data/ or *.duckdb.
- Shot x/y come from SPADL actions (105x68), never raw StatsBomb events (120x80).
- Never hard-code competition/season ids from memory; read them from StatsBomb's competitions.json.
- A step is done only when its Check passes; show me the command output, then stop.
