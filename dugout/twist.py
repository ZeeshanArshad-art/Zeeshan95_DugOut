"""Choose the highest-scoring legal XI in the supplied match window."""
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from .models import FantasyTeam
from .points import score_match, team_season_points
from .rules import ROLE_LIMITS, MAX_CREDITS, TEAM_SIZE, MAX_FROM_ONE_FRANCHISE


def best_legal_xi(players, season, roles):
    pool = sorted(players.values(), key=lambda player: player.player_id)
    n = len(pool)
    if n < TEAM_SIZE:
        raise ValueError("Not enough players to form an XI")
    games = list(season)
    cards = [score_match(game, roles) for game in games]
    totals = np.array([sum(card.get(p.name, {}).get("total", 0) for card in cards)
                       for p in pool], dtype=float)
    # Three binary vectors mark selected players, captain and vice-captain.
    selected, captain, vice = np.split(np.eye(3*n), 3)
    rules = [LinearConstraint(selected.sum(0), TEAM_SIZE, TEAM_SIZE),
             LinearConstraint(captain.sum(0), 1, 1),
             LinearConstraint(vice.sum(0), 1, 1),
             LinearConstraint(captain + vice - selected, -np.inf, 0),
             LinearConstraint(np.array([p.credits for p in pool]) @ selected, 0, MAX_CREDITS)]
    for role, (low, high) in ROLE_LIMITS.items():
        rows = selected[[p.role == role for p in pool]]
        rules.append(LinearConstraint(rows.sum(0), low, high))
    for club in sorted({p.franchise for p in pool}):
        rows = selected[[p.franchise == club for p in pool]]
        rules.append(LinearConstraint(rows.sum(0), 0, MAX_FROM_ONE_FRANCHISE))
    # The base score already includes both leaders once.
    objective = -np.concatenate([totals, totals, totals * 0.5])
    solution = milp(objective, integrality=1, bounds=Bounds(0, 1),
                    constraints=rules, options={"mip_rel_gap": 0.0})
    if not solution.success:
        raise ValueError("No optimal legal XI found for this player pool")
    picks, cap, vc = np.split(solution.x, 3)
    team = FantasyTeam("Zeus Auto XI", "Auto-pick")
    for player, picked in zip(pool, picks):
        if picked > 0.5:
            team.add_player(player)
    team.set_captain(pool[cap.argmax()], pool[vc.argmax()])
    team.validate()
    score = team_season_points(team, games, roles)["total"]
    return dict(**team.to_dict(), expected_points=score, credits_used=team.total_credits())
