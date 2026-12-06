"""Player and fantasy XI objects. No web or file dependencies."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal

from .errors import InvalidTeamError, PlayerNotFoundError
from .rules import ROLE_LIMITS, check_selection


@dataclass(frozen=True, slots=True)
class Player:
    player_id: str
    name: str
    franchise: str
    role: str
    credits: float

    @classmethod
    def from_row(cls, row):
        return cls(row["player_id"].strip().upper(), row["name"].strip(),
                   row["franchise"].strip(), row["role"].strip().upper(),
                   float(row["credits"]))

    def __str__(self) -> str:
        return f"{self.name} ({self.franchise}, {self.role}, {self.credits} cr)"


Pool = Mapping[str, Player]


def find_player(pool: Pool, player_id: str) -> Player:
    code = player_id.strip().upper()
    try:
        return pool[code]
    except KeyError:
        raise PlayerNotFoundError(code) from None


@dataclass(slots=True)
class FantasyTeam:
    team_name: str
    owner: str
    players: list[Player] = field(default_factory=list)
    captain: Player | None = None
    vice_captain: Player | None = None

    def add_player(self, player: Player) -> None:
        self.players.append(player)

    def set_captain(self, captain: Player, vice_captain: Player) -> None:
        self.captain, self.vice_captain = captain, vice_captain

    def total_credits(self) -> float:
        return float(sum(Decimal(str(p.credits)) for p in self.players))

    def count_by_role(self) -> dict[str, int]:
        counts = Counter(p.role for p in self.players)
        return {role: counts[role] for role in ROLE_LIMITS}

    def count_by_franchise(self) -> dict[str, int]:
        return dict(Counter(p.franchise for p in self.players))

    def check_rules(self) -> list[str]:
        return check_selection(self)

    def validate(self) -> None:
        problems = self.check_rules()
        if problems:
            raise InvalidTeamError(self.team_name, problems)

    @classmethod
    def from_dict(cls, data, players):
        from .loader import team_from_row
        return team_from_row(data, players)

    def to_dict(self) -> dict:
        return {
            "team_name": self.team_name,
            "owner": self.owner,
            "player_ids": [p.player_id for p in self.players],
            "captain": self.captain.player_id if self.captain else None,
            "vice_captain": self.vice_captain.player_id if self.vice_captain else None,
        }

    def __str__(self) -> str:
        return (
            f"{self.team_name} ({self.owner}) • {len(self.players)} players • "
            f"{self.total_credits()} credits"
        )


@dataclass
class League:
    name: str
    teams: dict[str, FantasyTeam] = field(default_factory=dict, init=False)

    def add_team(self, team):
        self.teams[team.owner] = team

    def find_team(self, owner):
        return self.teams.get(owner)

    def legal_teams(self):
        return [entry for entry in self.teams.values() if not entry.check_rules()]

    def rank_teams(self):
        return sorted(self.teams.values(), key=FantasyTeam.total_credits)
