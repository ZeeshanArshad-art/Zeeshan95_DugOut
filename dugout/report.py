"""Join batting, bowling and fielding by match before awarding bonuses."""
import pandas as pd
from .points import highest_bonus, RUNS_BONUS, HAUL_BONUS, team_season_points
from .season import add_flags, load_deliveries
from .tally import BOWLER_WICKETS, player_roles

COLUMNS = """player matches runs balls_faced strike_rate fours sixes wickets
overs_bowled runs_conceded economy maidens catches stumpings run_outs
batting_points bowling_points fielding_points total_points credits points_per_credit""".split()


def _group(frame, person):
    return frame.groupby(["match_id", frame[person].rename("player")])


def _bowling(d):
    d = d.assign(charged=d.runs_off_bat + d.wides + d.noballs,
                 wicket=d.wicket_kind.isin(BOWLER_WICKETS),
                 direct=d.wicket_kind.isin(["bowled", "lbw"]))
    totals = _group(d, "bowler").agg(conceded=("charged", "sum"), legal_balls=("legal_ball", "sum"),
                                       wickets=("wicket", "sum"), bowled_or_lbw=("direct", "sum"))
    overs = d.groupby(["match_id", "bowler", "innings", "over"])[["charged", "legal_ball"]].sum()
    maiden = overs.charged.eq(0) & overs.legal_ball.ge(6)
    totals["maidens"] = maiden.groupby(level=[0, 1]).sum().rename_axis(["match_id", "player"])
    return totals


def _fielding(d):
    # A caught-and-bowled dismissal has no separate catcher in the CSV.
    actor = d.fielder.mask(d.wicket_kind.eq("caught and bowled"), d.bowler)
    f = d.assign(actor=actor, catches=d.wicket_kind.isin(["caught", "caught and bowled"]),
                 stumpings=d.wicket_kind.eq("stumped"), run_outs=d.wicket_kind.eq("run out"))
    return _group(f[actor.ne("")], "actor")[["catches", "stumpings", "run_outs"]].sum()


def per_match_tallies(deliveries):
    d = add_flags(deliveries)
    bat = _group(d, "batter").agg(runs=("runs_off_bat", "sum"), balls_faced=("legal_ball", "sum"),
                                    fours=("is_four", "sum"), sixes=("is_six", "sum"))
    bat["dismissed"] = _group(d[d.player_out.ne("")], "player_out").size()
    return pd.concat([bat, _bowling(d), _fielding(d)], axis=1).fillna(0).astype(int)


def add_match_points(tallies, roles):
    t = tallies.reset_index()
    t["role"] = t.player.map(roles).fillna("BAT")
    duck = t.dismissed.gt(0) & t.balls_faced.gt(0) & t.runs.eq(0) & t.role.ne("BOWL")
    milestone = t.runs.map(lambda runs: highest_bonus(runs, RUNS_BONUS))
    haul = t.wickets.map(lambda count: highest_bonus(count, HAUL_BONUS))
    t["batting_points"] = t.runs + t.fours + 2*t.sixes + milestone - 2*duck
    t["bowling_points"] = 25*t.wickets + 8*t.bowled_or_lbw + 12*t.maidens + haul
    t["fielding_points"] = 8*t.catches + 12*t.stumpings + 6*t.run_outs
    t["total_points"] = t.batting_points + t.bowling_points + t.fielding_points
    return t


def build_report(deliveries, players):
    games = add_match_points(per_match_tallies(deliveries), player_roles(players))
    grouped = games.groupby("player")
    r = grouped.sum(numeric_only=True).rename(columns={"conceded": "runs_conceded"})
    r["matches"] = grouped.match_id.nunique()
    r["strike_rate"] = (100*r.runs / r.balls_faced.where(r.balls_faced > 0)).round(2)
    r["overs_bowled"] = (r.legal_balls / 6).round(1)
    r["economy"] = (6*r.runs_conceded / r.legal_balls.where(r.legal_balls > 0)).round(2)
    # A left join preserves players who have since left the league.
    prices = pd.Series({p.name: p.credits for p in players.values()}, name="credits")
    r = r.join(prices, how="left")
    r["points_per_credit"] = (r.total_points / r.credits).round(2)
    return r.reset_index()[COLUMNS].sort_values("total_points", ascending=False)


def best_value(report, min_points=200):
    eligible = report.total_points.ge(min_points) & report.credits.notna()
    return report[eligible].sort_values("points_per_credit", ascending=False)


def class_leaderboard(teams, matches, roles):
    games = list(matches)
    rows = [(t.owner, t.team_name, team_season_points(t, games, roles)["total"]) for t in teams]
    board = pd.DataFrame(rows, columns=["owner", "team_name", "total_points"])
    board = board.sort_values("total_points", ascending=False, kind="stable")
    board.insert(0, "rank", range(1, len(board)+1))
    return board.reset_index(drop=True)


def main():
    from .loader import DATA, load_players, load_teams
    from .matches import read_match, match_paths
    pool = load_players()
    report = build_report(load_deliveries(DATA / "deliveries.csv"), pool)
    report.to_csv("report.csv", index=False)
    print(f"Saved {len(report)} player rows to report.csv")
    print(best_value(report)[["player", "total_points", "points_per_credit"]].head().to_string(index=False))
    teams = load_teams(DATA / "class_teams.csv", pool)
    games = [read_match(path) for path in match_paths()]
    print(class_leaderboard(teams, games, player_roles(pool)).to_string(index=False))


if __name__ == "__main__":
    main()
