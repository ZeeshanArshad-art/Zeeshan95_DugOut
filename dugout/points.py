"""Score each match before adding it to the season."""
import numpy as np
from .tally import match_arrays

RUNS_BONUS = [(30, 8), (50, 16), (100, 32)]
HAUL_BONUS = [(3, 4), (4, 8), (5, 16)]
CAPTAIN_MULTIPLIER = 2.0
VICE_CAPTAIN_MULTIPLIER = 1.5


def total_runs(runs_off_bat):
    return int(np.sum(runs_off_bat))


def count_boundaries(runs_off_bat, value):
    return int(np.count_nonzero(np.asarray(runs_off_bat) == value))


def balls_faced(legal_ball):
    return int(np.count_nonzero(legal_ball))


def strike_rate(runs_off_bat, legal_ball):
    n = balls_faced(legal_ball)
    return round(total_runs(runs_off_bat) * 100 / n, 2) if n else 0.0


def highest_bonus(value, table):
    return max((award for minimum, award in table if value >= minimum), default=0)


def is_duck(runs_off_bat, legal_ball, dismissed, role):
    return bool(role != "BOWL" and dismissed and balls_faced(legal_ball)
                and total_runs(runs_off_bat) == 0)


def batting_points(card, role):
    bat = card["runs_off_bat"]
    runs = total_runs(bat)
    boundaries = count_boundaries(bat, 4) + 2 * count_boundaries(bat, 6)
    duck = is_duck(bat, card["legal_ball"], card["dismissed"], role)
    points = runs + boundaries + highest_bonus(runs, RUNS_BONUS)
    if duck:
        points -= 2
    return points


def overs_bowled(bowl_legal):
    return balls_faced(bowl_legal) / 6.0


def economy(conceded, bowl_legal):
    overs = overs_bowled(bowl_legal)
    return round(int(np.sum(conceded)) / overs, 2) if overs else 0.0


def maiden_overs(conceded, bowl_legal, bowl_over):
    # Each distinct over must have six legal balls and no charged runs.
    _, group = np.unique(bowl_over, return_inverse=True)
    runs = np.bincount(group, weights=conceded)
    legal = np.bincount(group, weights=bowl_legal)
    return int(np.count_nonzero((runs == 0) & (legal >= 6)))


def bowling_points(card):
    wickets = card["wickets_credited"]
    maidens = maiden_overs(card["conceded"], card["bowl_legal"], card["bowl_over"])
    return (25 * wickets + 8 * card["bowled_or_lbw"] + 12 * maidens
            + highest_bonus(wickets, HAUL_BONUS))


def fielding_points(card):
    return sum(card[key] * weight for key, weight in
               (("catches", 8), ("stumpings", 12), ("run_outs", 6)))


def innings_worm(runs_off_bat):
    return np.add.accumulate(runs_off_bat)


def card_points(card, role):
    scores = dict(batting=batting_points(card, role), bowling=bowling_points(card),
                  fielding=fielding_points(card))
    return dict(scores, total=sum(scores.values()), role=role)


def score_match(match, roles):
    result = {}
    for name, card in match_arrays(match).items():
        result[name] = card_points(card, roles.get(name, "BAT"))
    return result


def multiplier_for(player, team):
    for leader, factor in ((team.captain, CAPTAIN_MULTIPLIER),
                           (team.vice_captain, VICE_CAPTAIN_MULTIPLIER)):
        if leader and leader.player_id == player.player_id:
            return factor
    return 1.0


def team_match_points(team, match, roles):
    scores = score_match(match, roles)
    picks = []
    for player in team.players:
        raw = scores.get(player.name, {}).get("total", 0)
        factor = multiplier_for(player, team)
        picks.append(dict(name=player.name, base=raw, multiplier=factor, points=raw * factor))
    return dict(total=sum(p["points"] for p in picks), players=picks)


def team_season_points(team, matches, roles):
    totals = []
    for game in matches:
        totals.append(team_match_points(team, game, roles)["total"])
    return dict(total=sum(totals, 0.0), per_match=totals)
