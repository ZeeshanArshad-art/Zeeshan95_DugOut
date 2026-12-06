"""Six questions about the historical delivery data."""
import pandas as pd
from .tally import BOWLER_WICKETS


def load_deliveries(path="data/deliveries.csv"):
    return pd.read_csv(path, keep_default_na=False)


def add_flags(deliveries):
    d = deliveries
    return d.assign(is_four=d.runs_off_bat.eq(4), is_six=d.runs_off_bat.eq(6),
                    is_wicket=d.wicket_kind.ne(""), is_dot=d.total_runs.eq(0))


def most_sixes(deliveries, how_many=5):
    hitters = deliveries.loc[deliveries.runs_off_bat.eq(6), "batter"]
    return hitters.value_counts().nlargest(how_many)


def most_dot_balls(deliveries, how_many=5):
    bowlers = deliveries.loc[deliveries.total_runs.eq(0), "bowler"]
    return bowlers.value_counts().nlargest(how_many)


def highest_scoring_venue(deliveries):
    grounds = deliveries.groupby("venue")
    result = pd.DataFrame(dict(total_runs=grounds.total_runs.sum(),
                               matches=grounds.match_id.nunique()))
    result["runs_per_match"] = result.total_runs.div(result.matches).round(1)
    return result.sort_values("runs_per_match", ascending=False)


def run_rate_by_phase(deliveries):
    phases = pd.cut(deliveries.over, [-1, 5, 14, float("inf")],
                    labels=["powerplay", "middle", "death"])
    counts = deliveries.groupby(phases, observed=False)[["total_runs", "legal_ball"]].sum()
    rates = counts.total_runs.mul(6).div(counts.legal_ball.replace(0, float("nan")))
    return pd.Series(rates.round(2).to_dict())


def strike_rates(deliveries, min_balls=200):
    stats = deliveries.groupby("batter")[["runs_off_bat", "legal_ball"]].sum()
    stats.columns = ["runs", "balls_faced"]
    qualified = stats.loc[stats.balls_faced >= max(1, min_balls)].copy()
    qualified["strike_rate"] = qualified.runs.mul(100).div(qualified.balls_faced).round(2)
    return qualified.sort_values("strike_rate", ascending=False)


def wickets_by_bowler(deliveries, how_many=5):
    mask = deliveries.wicket_kind.isin(BOWLER_WICKETS)
    return deliveries.loc[mask, "bowler"].value_counts().nlargest(how_many)


def main():
    data = load_deliveries()
    questions = [("Most sixes", most_sixes), ("Most dot balls bowled", most_dot_balls),
                 ("Highest scoring ground", highest_scoring_venue),
                 ("Run rate by phase of the innings", run_rate_by_phase),
                 ("Fastest scorers (200 balls or more)", strike_rates),
                 ("Leading wicket-takers", wickets_by_bowler)]
    print(f"{len(data)} deliveries across {data.match_id.nunique()} matches")
    for number, (label, query) in enumerate(questions, 1):
        print(f"\n{number}. {label}")
        print(query(data).head(5).to_string())


if __name__ == "__main__":
    main()
