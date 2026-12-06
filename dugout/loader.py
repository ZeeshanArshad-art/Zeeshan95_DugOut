"""Read course fixtures and turn both team formats into domain objects."""

import csv
import json
import math
from pathlib import Path

from .models import FantasyTeam, Player, Pool, find_player
from .rules import ROLE_LIMITS

DATA = Path(__file__).resolve().parents[1] / "data"


def load_players(path: Path = DATA / "players.csv") -> dict[str, Player]:
    result = {}
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        for line, row in enumerate(csv.DictReader(stream), start=2):
            try:
                player = Player.from_row(row)
                if not all((player.name, player.franchise, player.player_id)):
                    raise ValueError("missing name, club or ID")
                if player.player_id in result:
                    raise ValueError(f"duplicate ID {player.player_id}")
                if player.role not in ROLE_LIMITS:
                    raise ValueError(f"unknown role {player.role}")
                if not math.isfinite(player.credits) or player.credits <= 0:
                    raise ValueError("credits must be finite and positive")
            except (KeyError, ValueError, AttributeError, TypeError) as exc:
                raise ValueError(f"{path}, line {line}: {exc}") from exc
            result[player.player_id] = player
    if not result:
        raise ValueError(f"{path}: empty player pool")
    return result


def read_team_rows(path: Path) -> list[dict]:
    path = Path(path)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        if path.suffix.lower() == ".csv":
            return list(csv.DictReader(stream))
        if path.suffix.lower() != ".json":
            raise ValueError(f"Expected a CSV or JSON file: {path}")
        rows = json.load(stream)
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError(f"{path}: expected a list of team objects")
    return rows


def team_from_row(row: dict, players: Pool) -> FantasyTeam:
    def required(key: str) -> str:
        val = row.get(key, row.get(key + "_id"))
        if not isinstance(val, str) or not val.strip():
            raise ValueError(f"Missing or invalid {key}")
        return val.strip()

    ids = row["player_ids"] if "player_ids" in row else required("players").split(";")
    if not isinstance(ids, list) or not all(
        isinstance(i, str) and i.strip() for i in ids
    ):
        raise ValueError("Expected a list of non-empty player IDs")
    team = FantasyTeam(required("team_name"), required("owner"))
    for code in ids:
        team.add_player(find_player(players, code))
    team.set_captain(
        find_player(players, required("captain")),
        find_player(players, required("vice_captain")),
    )
    return team


def load_team(path: Path, players: Pool) -> FantasyTeam | None:
    rows = read_team_rows(path)
    return team_from_row(rows[0], players) if rows else None


def load_teams_json(filename, players):
    path = Path(filename)
    if not path.exists():
        return []
    return [FantasyTeam.from_dict(row, players) for row in read_team_rows(path)]


def save_teams_json(filename, teams):
    path = Path(filename)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([team.to_dict() for team in teams], indent=2),
                    encoding="utf-8")


def load_teams(path, players):
    """Resolve a CSV or JSON collection against the existing player pool."""
    return [team_from_row(row, players) for row in read_team_rows(path)]
