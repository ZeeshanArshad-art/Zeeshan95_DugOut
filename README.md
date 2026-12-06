# The Dugout | Zeus Strikers

**Advanced Python for AI · Deliverable 2 · PSL fantasy cricket**

Build a fantasy XI from 142 players across eight franchises. See the budget change after a transfer, assign your captain and vice-captain, save the team and explore four match scorecards.

The starting team is **Zeus Strikers**, owned by **Zeeshan Arshad**. Shadab Khan captains the XI and Sikandar Raza is vice-captain. The XI uses 99.0 of its 100 credits. Edit the two name fields in the builder before registering to save your own version.

## Start on Windows

1. Install [Python 3.12](https://www.python.org/downloads/) with the Python launcher. Extract the entire ZIP into a folder where you can save files.
2. Double-click **Start_Dugout.bat**. The first start creates a local virtual environment and installs the packages. Internet access is needed for installation.
3. Keep the terminal open. If a browser tab does not open, visit [Team builder](http://127.0.0.1:8000/builder) or [Interactive API docs](http://127.0.0.1:8000/docs).
4. Press **Ctrl+C** in the terminal to stop the server. Reopen the launcher to return to your saved teams.

### Manual PowerShell setup

From the folder containing this README, run one line at a time.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn dugout.api:app
```

### macOS or Linux

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn dugout.api:app
```

You can also run `python -m uvicorn dugout.api:app` with the virtual environment active. If port 8000 is busy, use `python -m uvicorn dugout.api:app --port 8001` and visit [port 8001](http://127.0.0.1:8001/builder). The dashboard and Swagger UI use local assets.

## Demonstrate the project in two minutes

1. **Register the starting XI.** The green pitch shows 11 players and one credit left. Select **Register team**. Open **Saved teams** and load the saved XI. Its ID stays the same across server restarts.
2. **Try a transfer.** Select Shan Masood's shirt to remove him. Search for `P003` in the pool and add Hammad Azam. The cost becomes 100.5 and registration is disabled. Select **Load Zeus XI** to restore the original selection.
3. **Try a filter.** Choose Lahore Qalandars and BOWL. Five players match, including Haris Rauf. Clear the filters or reload the starter to see all 142 players.
4. **Explain a rejection.** In [Swagger UI](http://127.0.0.1:8000/docs), expand **POST /teams**, choose **Try it out**, set `vice_captain` to `P029` and select **Execute**. The API returns 400 because Shadab Khan already holds the captaincy. The failed request leaves the registry unchanged.
5. **Open Matches.** Match 1 shows Lahore Qalandars 199/6 and Hyderabad Kingsmen 130/10. Fakhar Zaman leads with 53. The totals come from the delivery records.

## Rules

Pick exactly 11 distinct players. Spend at most 100 credits and select at most seven players from one franchise. Choose two different members of the XI to lead the team.

| Role | Minimum | Maximum |
|---|---:|---:|
| Wicket-keeper (WK) | 1 | 2 |
| Batter (BAT) | 3 | 5 |
| All-rounder (AR) | 1 | 3 |
| Bowler (BOWL) | 3 | 5 |

## API reference

| Method | Path | Use |
|---|---|---|
| GET | `/` | Welcome message |
| GET | `/builder` | Zeus Strikers dashboard |
| GET | `/health` | Server status and roster size |
| GET | `/player-count` | Total players, compatible with the reference project |
| GET | `/players` | Combine optional `role`, `franchise` and `q` filters |
| GET | `/players/{player_id}` | Look up a player such as P089 |
| POST | `/teams` | Check and register an XI, returning 201 with its ID |
| GET | `/teams` | List all saved teams |
| GET | `/teams/{team_id}` | Retrieve one team, its leaders, role counts and credits |
| GET | `/franchises` | Part B1, counts calculated from the current CSV |
| GET | `/matches` | Four match scorecards with top three batters |

The browser reads the starter and rule limits from `/builder-config`. This internal helper is omitted from Swagger. The API validates every POST independently. Each accepted request creates a separate record.

| Status | Meaning | Example |
|---|---|---|
| 400 | Selection breaks one or more rules | The same player leads in both roles |
| 404 | The requested player or team does not exist | P999 |
| 422 | A required field is absent or has the wrong type | A string in place of the player list |
| 503 | The registry cannot be read or updated safely | Damaged JSON or missing folder permissions |

## Console checks and tests

Use the virtual environment's Python. On Windows, replace `python` with `.\.venv\Scripts\python.exe` if the environment is inactive.

```sh
python zeeshan_zeus.py
python scratch.py
python main.py
python match_report.py
python match_report.py data/matches/match_01.json
python -m pip install -r requirements-dev.txt
python -m unittest discover -v
```

The first two scripts display the XI and check franchise limits. The batch validator accepts Zeus Strikers, two of the six mixed examples and all three legal JSON examples. Both bad-team files finish with **6 of 6 refused**. The automated tests use temporary registries and cover filters, league rules, exact budget limits, invalid input, scorecards, concurrent saves and restart recovery. The included GitHub Actions workflow runs the checks on Windows and Linux when pushed to a repository with Actions enabled.

## Code guide

| File | Responsibility |
|---|---|
| `dugout/models.py` | Player and FantasyTeam classes, lookups and credit totals |
| `dugout/rules.py` | Central selection rules shared by the CLI and API |
| `dugout/loader.py` | Convert CSV and JSON records into the same Python objects |
| `dugout/errors.py` | Exceptions for unknown players, illegal teams and storage failures |
| `dugout/registry.py` | Pydantic request and response models, validation and atomic JSON saves |
| `dugout/api.py` | FastAPI endpoints, error responses and locally served Swagger UI |
| `dugout/matches.py` | Innings totals, overs, wickets, results and leading batters |
| `dugout/static/` | Browser interface, styles, interaction logic and Swagger assets |

### Local storage

The first successful registration creates `data/teams.json`. The service validates the XI before saving and writes changes to a temporary file before replacing the registry. Use **one server process and one worker** for this local JSON store. All users of the same running instance can view its teams. Keep it on localhost for coursework. If a damaged file causes 503, stop the server and back up the file before restoring a known good copy. Saved teams and virtual environments are excluded from Git.

To change the default XI permanently, edit the one row in `data/my_team.csv` and restart. Use semicolons between player IDs and keep the starter legal. The practice examples and tests assume the original Zeus selection.

### Course material

- [Two-page learning guide](Dugout_Learning_Guide.pdf)
- [Guided exercises and viva practice](LEARN.md)
- [Two illegal teams and the API responses](my_bad_teams.md)
- [Screenshot of the ten API operations](Dugout_API_Docs.png)
- [Source notes and attribution](SOURCES.md)

When adding this project to an existing Week 1 repository, review the changed files and retain the existing Git history. Keep the data and source notes together. Run the tests from a clean checkout before submitting your own repository link.
