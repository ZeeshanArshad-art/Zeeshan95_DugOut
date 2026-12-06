"""All selection limits live here. Both the CLI and API call these checks."""

from __future__ import annotations

from collections import Counter
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .models import FantasyTeam

TEAM_SIZE = 11
MAX_CREDITS = 100
MAX_FROM_ONE_FRANCHISE = 7
ROLE_LIMITS = {"WK": (1, 2), "BAT": (3, 5), "AR": (1, 3), "BOWL": (3, 5)}


def check_budget(team: FantasyTeam) -> list[str]:
    total = team.total_credits()
    if total > MAX_CREDITS:
        return [f"Team has {total} credits, but maximum is {MAX_CREDITS}"]
    return []


def check_players_count(team: FantasyTeam) -> list[str]:
    problems = []
    size = len(team.players)
    if size != TEAM_SIZE:
        problems.append(f"Select exactly {TEAM_SIZE} players (currently {size})")
    return problems


def check_no_duplicates(team: FantasyTeam) -> list[str]:
    problems = []
    counts = Counter(p.player_id for p in team.players)
    for code, count in counts.items():
        if count > 1:
            problems.append(f"Player {code} was picked {count} times")
    return problems


def check_franchise_limit(team: FantasyTeam) -> list[str]:
    problems = []
    for club, count in team.count_by_franchise().items():
        if count > MAX_FROM_ONE_FRANCHISE:
            problems.append(
                f"{club} has {count} players, maximum {MAX_FROM_ONE_FRANCHISE}"
            )
    return problems


def check_roles(team: FantasyTeam) -> list[str]:
    problems = []
    roles = team.count_by_role()
    for role, (low, high) in ROLE_LIMITS.items():
        if not low <= roles[role] <= high:
            problems.append(
                f"Select {low}–{high} {role} players (currently {roles[role]})"
            )
    return problems


def check_captains(team: FantasyTeam) -> list[str]:
    problems = []
    counts = {p.player_id for p in team.players}
    for label, player in (
        ("Captain", team.captain),
        ("Vice-captain", team.vice_captain),
    ):
        if player is None:
            problems.append(f"{label} is required")
        elif player.player_id not in counts:
            problems.append(f"{label} {player.name} is outside the selected XI")
    if (
        team.captain
        and team.vice_captain
        and team.captain.player_id == team.vice_captain.player_id
    ):
        problems.append("Captain and vice-captain cannot be the same player")
    return problems


def check_selection(team: FantasyTeam) -> list[str]:
    checks = (check_players_count, check_no_duplicates, check_franchise_limit,
              check_roles, check_captains, check_budget)
    return [issue for check in checks for issue in check(team)]
