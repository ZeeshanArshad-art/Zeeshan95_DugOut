"""Independent examples with hand-calculated expectations and course data."""
import numpy as np
import pytest
from dugout import points as p
from dugout.loader import team_from_row
from dugout.twist import best_legal_xi
from dugout.tally import match_arrays


def test_total_runs():
    """Only runs off the bat enter the batting total."""
    assert p.total_runs([0, 1, 4, 6]) == 11


def test_boundary_count():
    """A six must not count as a four."""
    assert p.count_boundaries([4, 6, 4], 4) == 2


def test_legal_balls():
    """Ignore entries marked as illegal deliveries."""
    assert p.balls_faced([1, 0, 1, 0]) == 2


def test_strike_rate():
    """Divide seven runs by three legal balls, rounding once."""
    assert p.strike_rate([1, 6, 0], [1, 1, 1]) == 233.33


def test_empty_rates():
    """No balls means neither rate divides by zero."""
    assert p.strike_rate([], []) == 0
    assert p.economy([], []) == 0


def test_milestones():
    """Do not stack bonuses at fifty or a hundred."""
    assert [p.highest_bonus(n, p.RUNS_BONUS) for n in (29, 30, 50, 100)] == [0, 8, 16, 32]


def test_duck():
    """Dismissed batters lose two points after facing a legal ball."""
    card = dict(runs_off_bat=[0], legal_ball=[1], dismissed=True)
    assert p.batting_points(card, "BAT") == -2


def test_duck_exceptions():
    """Bowlers, unbeaten batters and non-strikers avoid the penalty."""
    assert not p.is_duck([0], [1], True, "BOWL")
    assert not p.is_duck([0], [1], False, "BAT")
    assert not p.is_duck([], [], True, "BAT")


def test_six_bonus():
    """A four and a six earn thirteen points in total."""
    card = dict(runs_off_bat=[4, 6], legal_ball=[1, 1], dismissed=False)
    assert p.batting_points(card, "BAT") == 13


def test_overs():
    """Nine legal balls are one and a half overs."""
    assert p.overs_bowled([1]*9 + [0]) == 1.5


def test_economy():
    """Conceding nine from six legal balls costs nine per over."""
    assert p.economy([1, 2, 0, 0, 6, 0], [1]*6) == 9


def test_maiden():
    """Five dots do not make a second complete maiden."""
    assert p.maiden_overs([0]*11, [1]*11, [0]*6 + [1]*5) == 1
    card = dict(wickets_credited=0, bowled_or_lbw=0, conceded=[0]*6, bowl_legal=[1]*6, bowl_over=[0]*6)
    assert p.bowling_points(card) == 12


def test_wicket_bonus():
    """Three wickets, including one bowled, earn 75 + 8 + 4."""
    card = dict(wickets_credited=3, bowled_or_lbw=1, conceded=[], bowl_legal=[], bowl_over=[])
    assert p.bowling_points(card) == 87


def test_haul():
    """A five-wicket haul earns only the top bonus."""
    assert p.highest_bonus(5, p.HAUL_BONUS) == 16


def test_fielding():
    """One catch, one stumping and one run-out earn 26."""
    assert p.fielding_points(dict(catches=1, stumpings=1, run_outs=1)) == 26


def test_worm():
    """A dot ball leaves the cumulative score unchanged."""
    np.testing.assert_array_equal(p.innings_worm([4, 0, 6]), [4, 4, 10])


def test_super_over():
    """Super overs contribute no cards."""
    assert match_arrays({"innings": [{"super_over": True}]}) == {}


def test_leadership(team):
    """Only the two captains receive multipliers."""
    assert p.multiplier_for(team.captain, team) == 2
    assert p.multiplier_for(team.vice_captain, team) == 1.5
    assert p.multiplier_for(team.players[0], team) == 1


def test_match_total(team, games, roles):
    """Zeus scored 331 in the first fixture."""
    assert p.team_match_points(team, games[0], roles)["total"] == 331


def test_season_total(team, games, roles):
    """The twelve game total includes each leadership bonus once."""
    assert p.team_season_points(team, games, roles)["total"] == 1988


def test_historical_report(history):
    """Keep all historical players and reproduce the leader's score."""
    assert len(history) == 127
    assert history["Faheem Ashraf"] == 753


def test_points_api(client, team):
    """A newly registered team receives its points and latest breakdown."""
    team_id = client.post("/teams", json=team.to_dict()).json()["team_id"]
    result = client.get(f"/teams/{team_id}/points").json()
    assert result["total_points"] == 1988
    assert result["matches_played"] == 12
    assert len(result["players"]) == 11


def test_missing_team(client):
    """An unknown team must return 404."""
    assert client.get("/teams/345/points").status_code == 404


def test_twist_legal(pool, games, roles):
    """A full-budget XI passes all registration rules."""
    result = best_legal_xi(pool, games, roles)
    picked = team_from_row(result, pool)
    assert picked.check_rules() == []
    assert picked.total_credits() == 100


def test_twist_leaders(pool, games, roles):
    """The season optimum has two distinct leaders."""
    picked = best_legal_xi(pool, games, roles)
    assert (picked["captain"], picked["vice_captain"]) == ("P106", "P046")


def test_twist_value(client, team):
    """Compare the saved team with the optimal retrospective score."""
    i = client.post("/teams", json=team.to_dict()).json()["team_id"]
    result = client.get(f"/teams/{i}/suggest").json()
    assert result["your_points"] == 1988
    assert result["suggested_points"] == 3032
    assert result["points_left_on_the_table"] == 1044
    assert client.get("/teams/99999/suggest").status_code == 404


def test_twist_empty():
    """An empty pool cannot form a team."""
    with pytest.raises(ValueError, match="Not enough"):
        best_legal_xi({}, [], {})


def test_twist_endpoint(client):
    """Rescore the recommendation through the public API."""
    body = client.get("/twist").json()
    saved = client.post("/teams", json=body)
    assert saved.status_code == 201
    i = saved.json()["team_id"]
    assert client.get(f"/teams/{i}/points").json()["total_points"] == 3032


def test_twist_no_write(client):
    """Suggestions never create registrations."""
    assert client.get("/auto-pick").status_code == 200
    assert client.get("/teams").json() == {"count": 0, "teams": []}
