.\.venv\Scripts\python.exe -m pip install --upgrade pip
"""Display the original Week 1 selection using the shared player pool."""

from dugout.loader import DATA, load_players, load_team


def main():
    team = load_team(DATA / "my_team.csv", load_players())
    if team is None:
        raise SystemExit("No team in my_team.csv")
    team.validate()
    print(team)
    for number, player in enumerate(team.players, 1):
        label = (
            " (C)"
            if player == team.captain
            else " (VC)"
            if player == team.vice_captain
            else ""
        )
        print(f"{number:2}. {player.player_id}  {player}{label}")
    print("Players by role:", team.count_by_role())
    print("Captain:", team.captain.name)
    print("Vice-captain:", team.vice_captain.name)


if __name__ == "__main__":
    main()
