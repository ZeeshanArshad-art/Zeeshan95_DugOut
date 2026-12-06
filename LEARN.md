# Learn the Dugout API with your own XI

Start the server using the README. Open http://127.0.0.1:8000/docs. Keep the code open in your editor so you can follow each result back to the line that produced it.

## 1. Ask for one player

In **GET /players/{player_id}**, enter `P089` and choose **Execute**. Find Babar Azam, his role `BAT` and his price of 10.5 credits. The browser sent an HTTP request. The server replied with status 200 and a JSON object. In the response, `"name"` is a key and `"Babar Azam"` is its value.

Now try `P999`. Before executing, predict whether the server will close. You should see 404 with `{"detail":"Player P999 not found"}`. Try P089 again to confirm the server still responds.

**Connect it to the tea shop lab.** Asking the menu for “lassi” triggered a missing-key error. Here, `find_player()` in `dugout/models.py` checks the dictionary by player ID. A missing ID raises `PlayerNotFoundError`. The exception handler in `dugout/api.py` catches that exception and sends an HTTP response.

## 2. Register Zeus Strikers

Expand **POST /teams**, choose **Try it out**, leave the prefilled Zeus Strikers JSON in place and execute. A POST sends data to the server. JSON square brackets hold a list, so the eleven IDs belong inside `player_ids` as eleven separate strings.

| Step | Find it in the code | What happens to this request |
|---|---|---|
| Read the body | `TeamRequest` in `dugout/registry.py` | FastAPI uses the declared fields to check the JSON shape. A missing field or a string in place of the list triggers 422. |
| Build the XI | `team_from_row()` in `dugout/loader.py` | Each submitted ID becomes a Player object from the pool. The captain and vice-captain are looked up too. |
| Check the rules | `validate()` in `dugout/models.py` | `check_rules()` returns a list of problems. An empty list lets execution continue. |
| Save and reply | `register_team()` in `dugout/registry.py` | The function creates an ID, adds the team to the JSON file and returns its record. The POST route sends 201. |

Copy the ID into **GET /teams/{team_id}**. The budget was 100. The players cost 99.0. Predict the remaining credit before you look at the response.

## 3. Change one thing at a time

Start each round from a fresh copy of the working Zeus Strikers request. Predict the status first, then compare it with the right-hand column.

| Change | What you should see |
|---|---|
| Keep captain P029 and change vice-captain from P065 to P029 | **400.** Both IDs exist, but the same player has both jobs. The reply names the captain rule. |
| Change P076 to P003 in the XI | **400.** Shan Masood costs 6.0 and Hammad Azam costs 7.5. The new total is 99.0 − 6.0 + 7.5 = 100.5. |
| Change one selected ID to P999 | **404.** The request has eleven IDs, but one cannot be found in the pool. |
| Delete the entire `"captain": "P029",` line, keeping the surrounding JSON valid | **422.** The model requires a captain field, so FastAPI rejects this body before the registration function runs. |

A useful demonstration is to run **GET /health** after these four requests. It still reports 142 players. Ask yourself where to put `team.validate()` if the goal is to prevent a rejected team from reaching the saved file. Open `register_team()` to check your answer.

## 4. Explain the extra endpoint

Open **GET /franchises** and locate Lahore Qalandars. Its count is 18. In **GET /players**, enter `Lahore Qalandars` under franchise and `BOWL` under role. The intersection contains five bowlers. One is Haris Rauf, P066.

Read `franchise_counts()` in `dugout/api.py`. Every player contributes one to their club's count. Sorting the names gives the response a predictable order. If a new Lahore player joins the CSV, restarting the server reloads the roster and updates the count.

## 5. Follow the file handling

- **Why two input formats?** Open the first records of `bad_teams.csv` and `bad_teams.json`. The CSV stores the XI in one semicolon-separated cell called `players`. JSON has a `player_ids` list. `team_from_row()` turns either form into the same team.
- **Why catch an exception for each row?** `main.py` calls `report_on_row()` inside its loop. A bad ID ends work on just that row. The next row still gets checked.
- **What survives a restart?** Stop and restart Uvicorn. Use your earlier team ID again. `read_registered()` reads the JSON file from disk. The player pool is reloaded from the CSV at startup.
- **Why use a lock and a temporary file?** In the one-worker server, the lock makes overlapping registrations take turns updating the file. Writing a complete temporary file before replacing the old one lets readers see a complete version.
- **How does a match become a score?** Open `match_01.json`. Inside an innings, follow `overs`, then `deliveries`, then `runs.total`. `innings_runs()` adds those totals and any innings-level penalty runs. A delivery's total already includes extras.

## Rehearse without looking

1. A player ID is unknown. Which function discovers it? Which function chooses 404?
2. Lahore Lions costs exactly 100.0. What would go wrong if `check_budget()` used `>=`?
3. If the server saved the team before calling `validate()`, what would a client see and what could be left on disk?
4. Which part of the program would you edit to change the maximum number of players from one franchise?

**Check your reasoning.** (1) `find_player()` raises the exception and the route maps it to 404. (2) A legal team on the limit would be refused. (3) The client could see a rejection even though an illegal team had already been saved. (4) Change `MAX_FROM_ONE_FRANCHISE` in `dugout/rules.py`. Both the console and the API use it.
