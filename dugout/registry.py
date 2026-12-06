"""Validated JSON snapshots for a local, single-process API."""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    TypeAdapter,
    ValidationError,
)

from .errors import RegistryError
from .models import FantasyTeam
from .rules import MAX_CREDITS, TEAM_SIZE

Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)
]
Code = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_upper=True, min_length=1, max_length=32
    ),
]


class TeamRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    team_name: Name
    owner: Name
    player_ids: list[Code] = Field(
        max_length=200, description="Select 11 distinct player IDs."
    )
    captain: Code
    vice_captain: Code


class RegisteredTeam(TeamRequest):
    team_id: int = Field(gt=0)
    player_ids: list[Code] = Field(min_length=TEAM_SIZE, max_length=TEAM_SIZE)
    captain_name: str
    vice_captain_name: str
    credits_used: float = Field(ge=0, le=MAX_CREDITS)
    credits_left: float = Field(ge=0, le=MAX_CREDITS)
    count_by_role: dict[str, int]
    count_by_franchise: dict[str, int]


_records = TypeAdapter(list[RegisteredTeam])
_write_lock = Lock()


def read_registered(path: Path) -> list[RegisteredTeam]:
    try:
        raw = path.read_bytes()
        try:
            teams = _records.validate_json(raw)
        except ValidationError:
            # Older team files store just the five request fields.
            from .loader import load_players
            rows = TypeAdapter(list[TeamRequest]).validate_json(raw)
            players = load_players()
            teams = [_snapshot(FantasyTeam.from_dict(row.model_dump(), players), i)
                     for i, row in enumerate(rows, 1)]
        if len({team.team_id for team in teams}) != len(teams):
            raise RegistryError("Duplicate team IDs in registry")
        return teams
    except FileNotFoundError:
        return []
    except (OSError, ValueError, LookupError) as exc:
        raise RegistryError("Cannot read team registry") from exc


def _replace(path: Path, teams: list[RegisteredTeam]) -> None:
    tmp = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(
            dir=path.parent, prefix=".teams-", suffix=".tmp", delete=False
        ) as stream:
            tmp = Path(stream.name)
            stream.write(_records.dump_json(teams, indent=2))
            stream.flush()
            os.fsync(stream.fileno())
        # A reader can see the old snapshot or the new one, never a partial write.
        os.replace(tmp, path)
    except OSError as exc:
        raise RegistryError("Cannot write team registry") from exc
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def _snapshot(team, team_id):
    team.validate()
    used = team.total_credits()
    return RegisteredTeam(
        **team.to_dict(),
        team_id=team_id,
        captain_name=team.captain.name,
        vice_captain_name=team.vice_captain.name,
        credits_used=used,
        credits_left=round(MAX_CREDITS - used, 2),
        count_by_role=team.count_by_role(),
        count_by_franchise=team.count_by_franchise(),
    )


def register_team(team: FantasyTeam, path: Path) -> RegisteredTeam:
    team.validate()
    assert team.captain is not None and team.vice_captain is not None
    with _write_lock:
        saved = read_registered(path)
        record = _snapshot(team, 1 + max((t.team_id for t in saved), default=0))
        _replace(path, [*saved, record])
        return record
