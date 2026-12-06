"""Calculate scorecards from Cricsheet's innings → overs → deliveries format."""

import json
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

from .loader import DATA


def read_match(path: Path) -> dict:
    with Path(path).open(encoding="utf-8-sig") as stream:
        data = json.load(stream)
    if not isinstance(data, dict) or not isinstance(data.get("info"), dict):
        raise TypeError("Expected Cricsheet match information")
    if not isinstance(data.get("innings"), list):
        raise TypeError("Expected an innings list")
    return data


def balls(innings: dict) -> Iterator[dict]:
    for over in innings["overs"]:
        yield from over["deliveries"]


def innings_runs(innings: dict) -> int:
    # runs.total already includes delivery extras. Only add separate penalties.
    penalty = innings.get("penalty_runs", {})
    return (
        sum(ball["runs"]["total"] for ball in balls(innings))
        + penalty.get("pre", 0)
        + penalty.get("post", 0)
    )


def scorecard(match: dict) -> dict:
    info = match["info"]
    outcome = info.get("outcome", {})
    result = outcome.get("result", "No result").capitalize()
    if "winner" in outcome:
        result = f"{outcome['winner']} won"
        for unit, margin in outcome.get("by", {}).items():
            result += f" by {margin} {unit.rstrip('s') if margin == 1 else unit}"
    if outcome.get("method"):
        result += f" ({outcome['method']})"
    innings_rows = []
    scorers = Counter()
    for innings in match["innings"]:
        wickets = legal = 0
        for ball in balls(innings):
            extras = ball.get("extras", {})
            legal += int("wides" not in extras and "noballs" not in extras)
            wickets += sum(
                w["kind"] not in ("retired hurt", "retired not out")
                for w in ball.get("wickets", [])
            )
            if not innings.get("super_over"):
                scorers[ball["batter"]] += ball["runs"]["batter"]
        overs, remainder = divmod(legal, info.get("balls_per_over", 6))
        innings_rows.append(
            {
                "team": innings["team"],
                "runs": innings_runs(innings),
                "wickets": wickets,
                "overs": f"{overs}.{remainder}",
                "super_over": innings.get("super_over", False),
            }
        )
    return {
        "date": info["dates"][0],
        "teams": info["teams"],
        "venue": info.get("venue", "Venue unavailable"),
        "result": result,
        "innings": innings_rows,
        "top_scorers": [
            {"name": name, "runs": runs} for name, runs in scorers.most_common(3)
        ],
    }


def match_paths() -> list[Path]:
    return sorted((DATA / "matches").glob("match_*.json"))


load_match = read_match


def deliveries(match):
    for innings in match["innings"]:
        for over in innings["overs"]:
            for delivery in over["deliveries"]:
                yield innings["team"], over["over"], delivery


def is_ball_faced(delivery):
    return not {"wides", "noballs"}.intersection(delivery.get("extras", {}))


def batter_runs(match, batter):
    return sum(ball["runs"]["batter"] for _, _, ball in deliveries(match)
               if ball["batter"] == batter)
