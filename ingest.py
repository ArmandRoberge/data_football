"""Open football data -> Parquet (games, teams, players, events, actions) in data/raw/<provider>/."""
import argparse
import glob
import json
import re
import sys
import warnings
from pathlib import Path

import pandas as pd
import yaml
from socceraction.data.statsbomb import StatsBombLoader
from socceraction.data.wyscout import PublicWyscoutLoader
from socceraction.spadl import add_names, play_left_to_right
from socceraction.spadl import statsbomb as spadl_statsbomb
from socceraction.spadl import wyscout as spadl_wyscout

warnings.filterwarnings("ignore")  # statsbombpy NoAuthWarning on every call
RAW = Path("data/raw")
WYSCOUT_SRC = RAW / "wyscout_src"
SHOTS = ["shot", "shot_freekick", "shot_penalty"]
EVENT_SORT = {
    "statsbomb": ["game_id", "index"],
    "wyscout": ["game_id", "period_id", "milliseconds", "event_id"],
}


def to_json(v):
    # Parquet can't hold mixed nested values; null stays null (360 frames are often missing).
    return json.dumps(v, sort_keys=True, default=str) if isinstance(v, (dict, list)) else None


def statsbomb_games(cfg):
    loader = StatsBombLoader(getter="remote", creds={"user": None, "passwd": None})
    games = []
    for c in cfg["competitions"]:
        g = loader.games(c["competition_id"], c["season_id"])
        print(f'{c["name"]}: {len(g)} games')
        games.append(g)
    return loader, pd.concat(games, ignore_index=True)


def wyscout_games(cfg):
    if not (WYSCOUT_SRC / "competitions.json").exists():
        WYSCOUT_SRC.mkdir(parents=True, exist_ok=True)
        PublicWyscoutLoader(root=str(WYSCOUT_SRC), download=True)
    loader = PublicWyscoutLoader(root=str(WYSCOUT_SRC))
    comps = loader.competitions()
    comps = comps[comps.competition_name.isin(cfg["competitions"])]
    assert len(comps) == len(cfg["competitions"]), "competition missing from Wyscout dataset"
    games = []
    for c in comps.itertuples():
        g = loader.games(c.competition_id, c.season_id)
        print(f"{c.competition_name}: {len(g)} games")
        games.append(g)
    games = pd.concat(games, ignore_index=True)
    # loader.games has no score; take the final score from the raw match files
    score = {}
    for f in glob.glob(str(WYSCOUT_SRC / "matches_*.json")):
        for m in json.load(open(f)):
            for t in m["teamsData"].values():
                score[(m["wyId"], t["side"])] = max(t["score"], t["scoreET"])  # score excludes extra time; scoreET is the running total after it
    games["home_score"] = [score[(g, "home")] for g in games.game_id]
    games["away_score"] = [score[(g, "away")] for g in games.game_id]
    return loader, games


def unescape_names(teams):
    """Wyscout team names carry literal \\uXXXX escapes (e.g. 1. FC K\\u00f6ln); decode them."""
    teams["team_name"] = teams.team_name.map(lambda s: re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), s))
    return teams


def check_goals(games, actions):
    """Goals per game/team: own successful shots + opponent own goals must equal the official score."""
    a = actions[actions.period_id != 5]
    shots = a[a.type_name.isin(SHOTS) & (a.result_name == "success")].groupby(["game_id", "team_id"]).size()
    own = a[a.result_name == "owngoal"].groupby(["game_id", "team_id"]).size()
    bad = []
    for g in games.itertuples():
        for team, opp, score in [(g.home_team_id, g.away_team_id, g.home_score), (g.away_team_id, g.home_team_id, g.away_score)]:
            got = shots.get((g.game_id, team), 0) + own.get((g.game_id, opp), 0)
            if got != score:
                bad.append((g.game_id, team, score, got))
    print(f"goals reconciliation: {len(games)} games, {len(bad)} team mismatches (game_id, team_id, official, ours)")
    for b in bad:
        print("  ", b)


def ingest(provider, cfg, dry_run):
    print(f"== {provider}")
    loader, games = {"statsbomb": statsbomb_games, "wyscout": wyscout_games}[provider](cfg)
    print(f"total: {len(games)} games")
    if dry_run:
        return

    spadl = {"statsbomb": spadl_statsbomb, "wyscout": spadl_wyscout}[provider]
    teams, players, events, actions = [], [], [], []
    for i, g in enumerate(games.itertuples(), 1):
        ev = loader.events(g.game_id, load_360=True) if provider == "statsbomb" else loader.events(g.game_id)
        teams.append(loader.teams(g.game_id))
        players.append(loader.players(g.game_id))
        events.append(ev)
        # SPADL puts the away team right-to-left; flip so every team attacks left-to-right
        acts = add_names(spadl.convert_to_actions(ev, g.home_team_id))
        actions.append(play_left_to_right(acts, g.home_team_id))
        print(f"\r{i}/{len(games)}", end="", file=sys.stderr)
    print(file=sys.stderr)

    tables = {
        "games": games.sort_values("game_id"),
        "teams": unescape_names(pd.concat(teams).drop_duplicates("team_id").sort_values("team_id")),
        "players": pd.concat(players).sort_values(["game_id", "player_id"]),
        "events": pd.concat(events).sort_values(EVENT_SORT[provider]),
        "actions": pd.concat(actions).sort_values(["game_id", "action_id"]),
    }
    out = RAW / provider
    out.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        df = df.reset_index(drop=True)
        df.insert(0, "provider", provider)
        for col in [c for c in df.columns if df[c].map(lambda v: isinstance(v, (dict, list))).any()]:
            df[col] = df[col].map(to_json)
        df.to_parquet(out / f"{name}.parquet", index=False)
        print(f"{name}: {len(df)} rows")
    check_goals(tables["games"], tables["actions"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="list games per competition and exit")
    ap.add_argument("--provider", choices=["statsbomb", "wyscout"], help="default: all in config.yml")
    args = ap.parse_args()
    cfg = yaml.safe_load(open("config.yml"))
    providers = [args.provider] if args.provider else list(cfg)
    for p in providers:
        ingest(p, cfg[p], args.dry_run)


if __name__ == "__main__":
    main()
