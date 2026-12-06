"""Print scores and leading batters for one Cricsheet file or all course matches."""

import argparse
from pathlib import Path

from dugout.matches import match_paths, read_match, scorecard


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("match", nargs="?", type=Path)
    args = parser.parse_args()
    paths = [args.match] if args.match else match_paths()
    if not paths:
        parser.error("No matches in data/matches. Supply a JSON file path.")
    failed = False
    for path in paths:
        try:
            card = scorecard(read_match(path))
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            IndexError,
            AttributeError,
        ) as exc:
            print(f"Cannot report {path.name}: {exc}")
            failed = True
            continue
        print(f"\n{path.name} | {card['date']} | {card['venue']}")
        for entry in card["innings"]:
            label = " (super over)" if entry["super_over"] else ""
            print(
                f"  {entry['team']}{label}: {entry['runs']}/{entry['wickets']} "
                f"({entry['overs']} overs)"
            )
        print("  " + card["result"])
        print(
            "  Top scorers: "
            + ", ".join(f"{p['name']} {p['runs']}" for p in card["top_scorers"])
        )
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
