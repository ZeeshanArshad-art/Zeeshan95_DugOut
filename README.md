# The Dugout | Zeus Strikers

Zeeshan Arshad · Advanced Python for AI · Weeks 3 and 4

Register a PSL fantasy XI, replay 12 matches and compare players using a separate season of historical deliveries. The default Zeus Strikers XI costs 99 credits and scores **1,988 points**.

## 1. Install from a clean clone

Use Git, 64-bit Python 3.12 and an internet connection for installation. Run each command from the repository root after cloning. If you already extracted the source ZIP, open its folder and start at the virtual environment step.

```sh
git clone --branch v1.0 https://github.com/ZeeshanArshad-art/Zeeshan95_DugOut.git Dugout
cd Dugout
```

Windows PowerShell. If 3.12 is missing, install it first with the Python install manager using `py install 3.12`.

```powershell
py -3.12 -m venv .venv
$env:Path = "$PWD\.venv\Scripts;$env:Path"
python -m pip install -r requirements.txt
python -m pip check
```

macOS or Linux

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
```

Keep using this terminal. In a new terminal repeat the PATH or activation line from the project root. No database or API key is required.

## 2. Run the API

```sh
python -m uvicorn dugout.api:app
```

Leave it running and open [Swagger](http://127.0.0.1:8000/docs) or the [team builder](http://127.0.0.1:8000/builder). In Swagger expand a route and select **Try it out**, then **Execute**. Stop the server with Ctrl+C before entering further commands. If port 8000 is busy, append `--port 8001` and change the browser port too.

| Request | Expected result |
|---|---|
| GET /health | 142 players |
| GET /players?role=BOWL | 58 bowlers |
| GET /franchises | Player counts across eight franchises |
| POST /teams | Use the prefilled Zeus example. Copy the returned team_id from the 201 response. |
| GET /teams/{team_id}/points | Enter that ID. Zeus returns 1988.0, twelve totals and the latest player breakdown. An unknown ID returns 404. |
| GET /season/report | 127 historical player records |
| GET /twist | A suggested XI ready for registration |

The first successful registration creates data/teams.json locally. Use one worker. [Two illegal team examples](my_bad_teams.md) show exact rejection responses. [Swagger screenshot](Week3_Points.png) shows the points call.

## 3. Scoring rules

The match tally excludes super overs. Wides and no-balls do not count as balls faced. Run-outs give no bowler wicket. Each run scores one, a four adds one and a six adds two. The highest qualifying 30/50/100 bonus adds 8/16/32. A dismissed non-bowler on zero after a legal delivery loses two.

A credited wicket earns 25, bowled or lbw adds eight and a complete maiden earns 12. Three, four or five wickets earn only the highest applicable 4/8/16 bonus. A catch earns eight, a stumping 12 and a run-out six. The captain gets 2× and the vice-captain 1.5× once per match. Missing players earn zero.

## 4. Season report and leaderboard

```sh
python check_points.py
python check_report.py
python -m dugout.season
python -m dugout.report
python score.py
```

Expected results include 42 right, all report columns matching to one decimal and seven matching owners. The 12 JSON matches put Bilal's Gully Strikers first with 2,172.5. The separate historical CSV has 7,672 deliveries from 34 matches. The report scores each match before summing and writes [report.csv](report.csv) without an index. Players absent from the current pool retain blank credit values.

| Historical question | Result |
|---|---|
| Most sixes | Hassan Nawaz, 28 |
| Most dots bowled | Shaheen Shah Afridi, 114 |
| Highest scoring venue | Rawalpindi Cricket Stadium, 364.2 runs per match |
| Runs per over by phase | Powerplay 9.14, middle 8.36, death 10.97 |
| Highest strike rate with 200+ balls | Hassan Nawaz, 163.52 |
| Most wickets | Shaheen Shah Afridi, 19 |

## 5. Auto-pick twist

Register Zeus Strikers and use the returned ID in GET /teams/{team_id}/suggest. The result shows 1,988 points for Zeus and 3,032 for the best legal selection, a difference of 1,044. An unknown ID returns 404. See [the live response](Zeus_Suggestion.png).

The optimiser uses one yes/no decision for each player and each leadership role. It selects 11 players within 100 credits, enforces the franchise and role limits, and selects two distinct leaders from the XI. It maximises the 12-match score with the captain and vice-captain bonuses included. The result measures hindsight, not a forecast. P106 captains the suggested XI and P046 is vice-captain. GET /twist returns a request body for POST /teams. Use GET /players and GET /teams with their count and players or teams fields.

## 6. Tests and independent review

```sh
pytest -q tests
python check_tests.py
```

Expect 53 passing tests, including 29 top-level tests and six Auto-pick tests. The checker counts top-level tests only. Stop the server before running it. It temporarily changes the fifty bonus, duck penalty, franchise limit and captain multiplier one at a time, then restores the source. All four should be caught. A test-client deprecation warning may appear.

A classmate should clone v1.0, follow this README alone and open a [signed stranger-test issue](https://github.com/ZeeshanArshad-art/Zeeshan95_DugOut/issues/new?template=stranger-test.md) using their own account. Include actual results and unclear steps.

## 7. Demo, sources and remaining work

[Demo and class message](DEMO.md) · [AI use](AI_NOTES.md) · [Data sources](SOURCES.md)

Known gaps: the original fixture file, named test skeleton and README template were unavailable. This project uses equivalent local files and a runner reconstructed from the PDF. Classmate sign-off and demo attendance remain unverified.
