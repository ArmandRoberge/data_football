"""StatsBomb open data -> Parquet (games, teams, players, events, actions) in data/raw/statsbomb/."""
import argparse
import json
import sys
import warnings
from pathlib import Path

import pandas as pd
import yaml
from socceraction.data.statsbomb import StatsBombLoader
from socceraction.spadl import add_names, play_left_to_right
from socceraction.spadl.statsbomb import convert_to_actions

warnings.filterwarnings("ignore")  # statsbombpy NoAuthWarning on every call
OUT = Path("data/raw/statsbomb")


def to_json(v):
    # Parquet can't hold mixed nested values; null stays null (360 frames are often missing).
    return json.dumps(v, sort_keys=True, default=str) if isinstance(v, (dict, list)) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="list games per competition and exit")
    cfg = yaml.safe_load(open("config.yml"))
    loader = StatsBombLoader(getter="remote", creds={"user": None, "passwd": None})

    games = []
    for c in cfg["competitions"]:
        g = loader.games(c["competition_id"], c["season_id"])
        print(f'{c["name"]}: {len(g)} games')
        games.append(g)
    games = pd.concat(games, ignore_index=True)
    print(f"total: {len(games)} games")
    if ap.parse_args().dry_run:
        return

    teams, players, events, actions = [], [], [], []
    for i, g in enumerate(games.itertuples(), 1):
        ev = loader.events(g.game_id, load_360=True)
        teams.append(loader.teams(g.game_id))
        players.append(loader.players(g.game_id))
        events.append(ev)
        # SPADL puts the away team right-to-left; flip so every team attacks left-to-right
        acts = add_names(convert_to_actions(ev, g.home_team_id))
        actions.append(play_left_to_right(acts, g.home_team_id))
        print(f"\r{i}/{len(games)}", end="", file=sys.stderr)
    print(file=sys.stderr)

    tables = {
        "games": games.sort_values("game_id"),
        "teams": pd.concat(teams).drop_duplicates("team_id").sort_values("team_id"),
        "players": pd.concat(players).sort_values(["game_id", "player_id"]),
        "events": pd.concat(events).sort_values(["game_id", "index"]),
        "actions": pd.concat(actions).sort_values(["game_id", "action_id"]),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        df = df.reset_index(drop=True)
        df.insert(0, "provider", cfg["provider"])
        for col in [c for c in df.columns if df[c].map(lambda v: isinstance(v, (dict, list))).any()]:
            df[col] = df[col].map(to_json)
        df.to_parquet(OUT / f"{name}.parquet", index=False)
        print(f"{name}: {len(df)} rows")


if __name__ == "__main__":
    main()
