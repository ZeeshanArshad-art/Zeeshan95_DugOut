"""Run the Week 2 checks on every team, including rows with unknown players."""

from dugout.errors import InvalidTeamError, PlayerNotFoundError
from dugout.loader import DATA, load_players, read_team_rows, team_from_row


def report_on_row(row, players):
    try:
        team = team_from_row(row, players)
        team.validate()
    except InvalidTeamError as error:
        problems = error.problems
    except (PlayerNotFoundError, ValueError) as error:
        problems = [str(error)]
    else:
        print(f"  {team.team_name}: LEGAL ({team.total_credits()} credits)")
        return True
    print(f"  {row.get('team_name', 'Unnamed team')}: REJECTED")
    for problem in problems:
        print(f"    - {problem}")
    return False


def main():
    players = load_players(DATA / "players.csv")
    print(f"Loaded {len(players)} players.")
    for filename in (
        "my_team.csv",
        "sample_teams.csv",
        "good_teams.json",
        "bad_teams.csv",
        "bad_teams.json",
    ):
        print(f"\n{filename}")
        rows = read_team_rows(DATA / filename)
        rejected = 0
        for row in rows:
            if not report_on_row(row, players):
                rejected += 1
        print(f"  {rejected} of {len(rows)} refused.")


if __name__ == "__main__":
    main()
