import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from dugout.api import create_app
from dugout.errors import InvalidTeamError, PlayerNotFoundError
from dugout.loader import DATA, load_players, load_team, read_team_rows, team_from_row
from dugout.matches import innings_runs, match_paths, read_match, scorecard


class LeagueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pool = load_players()

    def test_zeus(self):
        team = load_team(DATA / "my_team.csv", self.pool)
        team.validate()
        self.assertEqual(team.total_credits(), 99)
        self.assertEqual(team.count_by_role(), {"WK": 1, "BAT": 4, "AR": 2, "BOWL": 4})
        self.assertEqual(team.captain.name, "Shadab Khan")
        self.assertEqual(team.vice_captain.name, "Sikandar Raza")

    def test_good_teams_and_exact_limit(self):
        rows = read_team_rows(DATA / "good_teams.json")
        self.assertEqual(len(rows), 3)
        self.assertEqual(team_from_row(rows[0], self.pool).total_credits(), 100)
        for row in rows:
            team_from_row(row, self.pool).validate()

    def test_week_one_samples(self):
        teams = [
            team_from_row(r, self.pool)
            for r in read_team_rows(DATA / "sample_teams.csv")
        ]
        self.assertEqual(
            [bool(t.check_rules()) for t in teams],
            [False, False, True, True, True, True],
        )
        self.assertGreaterEqual(len(teams[4].check_rules()), 3)

    def test_bad_files_reject_every_row_for_the_expected_reason(self):
        reasons = ["104.5", "exactly 11", "WK", "Rawalpindiz", "outside", "P999"]
        for name in ("bad_teams.csv", "bad_teams.json"):
            rows = read_team_rows(DATA / name)
            self.assertEqual(len(rows), 6)
            for row, reason in zip(rows, reasons, strict=True):
                with (
                    self.subTest(file=name, team=row["team_name"]),
                    self.assertRaisesRegex(
                        (PlayerNotFoundError, InvalidTeamError), reason
                    ),
                ):
                    team_from_row(row, self.pool).validate()

    def test_repeated_and_invalid_pool_records(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "players.csv"
            header = "player_id,name,role,franchise,credits\n"
            row = "P001,Ali,BAT,Club,7.5\n"
            for extra in (row, "P002,Ali,WK,Club,nan\n", "P002,Ali,XX,Club,5\n"):
                path.write_text(header + row + extra, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "line 3"):
                    load_players(path)

    def test_empty_squad_reports_problems(self):
        team = load_team(DATA / "my_team.csv", self.pool)
        team.players.clear()
        team.captain = team.vice_captain = None
        with self.assertRaises(InvalidTeamError) as caught:
            team.validate()
        self.assertEqual(len(caught.exception.problems), 7)


class ScoreTests(unittest.TestCase):
    def test_all_twelve_scorecards(self):
        cards = [scorecard(read_match(path)) for path in match_paths()]
        self.assertEqual(
            [[s["runs"] for s in m["innings"]] for m in cards],
            [[199, 130], [181, 167], [214, 218], [171, 175], [174, 134], [128, 131], [225, 227], [183, 189], [197, 199], [185, 165], [156, 157], [166, 167]],
        )
        self.assertEqual(
            cards[0]["top_scorers"][0], {"name": "Fakhar Zaman", "runs": 53}
        )
        self.assertEqual(cards[2]["innings"][1]["overs"], "19.1")
        self.assertEqual(cards[3]["innings"][1]["wickets"], 5)

    def test_extras_and_innings_penalties(self):
        ball = {
            "runs": {"batter": 4, "extras": 1, "total": 5},
            "extras": {"noballs": 1},
        }
        innings = {
            "overs": [{"deliveries": [ball]}],
            "penalty_runs": {"pre": 5, "post": 5},
        }
        self.assertEqual(innings_runs(innings), 15)


class ApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "teams.json"
        self.client = self.new_client()
        self.addAsyncCleanup(self.client.aclose)
        self.body = (await self.client.get("/builder-config")).json()["starter"]

    def new_client(self):
        transport = httpx.ASGITransport(app=create_app(self.path))
        return httpx.AsyncClient(transport=transport, base_url="http://local")

    async def test_health_and_player_lookup(self):
        self.assertEqual((await self.client.get("/health")).json()["players"], 142)
        self.assertEqual(
            (await self.client.get("/player-count")).json()["total_players"], 142
        )
        player = (await self.client.get("/players/p089")).json()
        self.assertEqual((player["name"], player["credits"]), ("Babar Azam", 10.5))
        self.assertEqual((await self.client.get("/players/P999")).status_code, 404)
        self.assertEqual((await self.client.get("/teams/123")).status_code, 404)

    async def test_filters_and_counts(self):
        clubs = (await self.client.get("/franchises")).json()
        self.assertEqual(list(clubs), sorted(clubs))
        self.assertEqual(sum(clubs.values()), 142)
        self.assertEqual(clubs["Lahore Qalandars"], 18)
        self.assertEqual(len((await self.client.get("/players?role=BOWL")).json()["players"]), 58)
        rows = (
            await self.client.get("/players?role=bowl&franchise=lahore+qalandars")
        ).json()["players"]
        self.assertEqual(len(rows), 5)
        self.assertIn("P066", [p["player_id"] for p in rows])
        self.assertEqual((await self.client.get("/players?q=zzzzzzz")).json()["players"], [])

    async def test_register_and_restart(self):
        response = await self.client.post("/teams", json=self.body)
        self.assertEqual(response.status_code, 201)
        saved = response.json()
        self.assertEqual((saved["credits_used"], saved["credits_left"]), (99, 1))
        async with self.new_client() as fresh:
            self.assertEqual(
                (await fresh.get(f"/teams/{saved['team_id']}")).json(), saved
            )
            self.assertEqual((await fresh.get("/teams")).json()["teams"], [{k: saved[k] for k in ("team_id", "team_name", "owner", "credits_used")}])

    async def test_two_documented_failures_never_write(self):
        for case in read_team_rows(DATA / "my_bad_teams.json"):
            reply = await self.client.post("/teams", json=case["request"])
            self.assertEqual(reply.status_code, 400)
            self.assertEqual(reply.json(), case["response"])
        self.assertFalse(self.path.exists())

    async def test_duplicate_and_outside_leader(self):
        ids = list(self.body["player_ids"])
        ids[2] = ids[1]
        reply = await self.client.post(
            "/teams", json={**self.body, "player_ids": ids, "captain": "P003"}
        )
        self.assertEqual(reply.status_code, 400)
        self.assertIn("picked 2 times", reply.text)
        self.assertIn("outside", reply.text)

    async def test_unknown_id_and_bad_shape(self):
        for field, value, status in [
            ("captain", "P999", 404),
            ("player_ids", "P089", 422),
            ("owner", "  ", 422),
            ("unexpected", 1, 422),
        ]:
            reply = await self.client.post("/teams", json={**self.body, field: value})
            self.assertEqual(reply.status_code, status)
        del self.body["captain"]
        self.assertEqual(
            (await self.client.post("/teams", json=self.body)).status_code, 422
        )
        self.assertFalse(self.path.exists())

    async def test_invalid_registry_is_preserved(self):
        for original in ("{", "{}", "[{}]"):
            self.path.write_text(original, encoding="utf-8")
            with self.assertLogs("dugout.api", level="ERROR"):
                reply = await self.client.post("/teams", json=self.body)
            self.assertEqual(reply.status_code, 503)
            self.assertEqual(self.path.read_text(), original)

    async def test_failed_replace_preserves_earlier_save(self):
        await self.client.post("/teams", json=self.body)
        previous = self.path.read_bytes()
        with (
            patch("dugout.registry.os.replace", side_effect=OSError("disk error")),
            self.assertLogs("dugout.api", level="ERROR"),
        ):
            reply = await self.client.post("/teams", json=self.body)
        self.assertEqual(reply.status_code, 503)
        self.assertEqual(previous, self.path.read_bytes())
        self.assertFalse(list(self.path.parent.glob("*.tmp")))

    async def test_parallel_registration(self):
        replies = await asyncio.gather(
            *(self.client.post("/teams", json=self.body) for _ in range(12))
        )
        self.assertEqual({r.status_code for r in replies}, {201})
        self.assertEqual({r.json()["team_id"] for r in replies}, set(range(1, 13)))
        self.assertEqual(len(json.loads(self.path.read_text())), 12)

    async def test_browser_files_and_openapi_example(self):
        for url in (
            "/",
            "/docs",
            "/static/app.js",
            "/static/style.css",
            "/static/swagger/swagger-ui-bundle.js",
        ):
            self.assertEqual((await self.client.get(url)).status_code, 200)
        spec = (await self.client.get("/openapi.json")).json()
        content = spec["paths"]["/teams"]["post"]["requestBody"]["content"]
        self.assertEqual(
            content["application/json"]["examples"]["zeus"]["value"], self.body
        )
        self.assertEqual(len((await self.client.get("/matches")).json()), 12)

    async def test_reference_responses(self):
        self.assertEqual((await self.client.get("/")).json(),
                         {"message": "Welcome to The Dugout"})
        saved = (await self.client.post("/teams", json=self.body)).json()
        self.assertEqual(saved["captain"], "Shadab Khan")
        self.assertEqual(saved["vice_captain"], "Sikandar Raza")
        self.assertEqual(set(saved), {"team_id", "owner", "team_name", "captain",
                         "vice_captain", "credits_used", "credits_left", "count_by_role", "players"})

    async def test_simple_json_compatibility(self):
        from dugout.loader import save_teams_json, load_teams_json
        from dugout.models import FantasyTeam, League
        pool = load_players()
        league = League("PSL")
        league.add_team(FantasyTeam.from_dict(self.body, pool))
        save_teams_json(self.path, league.legal_teams())
        self.assertEqual(load_teams_json(self.path, pool), league.rank_teams())
        self.assertEqual((await self.client.get("/teams/1")).status_code, 200)
        self.assertEqual((await self.client.post("/teams", json=self.body)).json()["team_id"], 2)

    async def test_illegal_examples(self):
        for row in read_team_rows(DATA.parent / "illegal_team_examples.json"):
            response = await self.client.post("/teams", json=row)
            self.assertEqual(response.status_code, 400)
            self.assertTrue(response.json()["detail"]["problems"])
        self.assertFalse(self.path.exists())

    async def test_portal_fixtures(self):
        for row in read_team_rows(DATA / "good_teams.json"):
            response = await self.client.post("/teams", json=row)
            self.assertEqual(response.status_code, 201, response.text)
            saved = response.json()
            fetched = await self.client.get(f"/teams/{saved['team_id']}")
            self.assertEqual(fetched.json(), saved)
            self.assertEqual(saved["team_name"], row["team_name"])
            self.assertAlmostEqual(saved["credits_used"] + saved["credits_left"], 100)

        expected = [(400, "credits"), (400, "11 players"), (400, "WK"),
                    (400, "maximum 7"), (400, "outside"), (404, "P999")]
        rows = read_team_rows(DATA / "bad_teams.json")
        self.assertEqual(len(rows), len(expected))
        for row, (status, reason) in zip(rows, expected):
            reply = await self.client.post("/teams", json=row)
            self.assertEqual(reply.status_code, status, reply.text)
            self.assertIn(reason, reply.text)
        self.assertEqual(len((await self.client.get("/teams")).json()["teams"]), 3)
        self.assertEqual((await self.client.get("/health")).json()["players"], 142)

    async def test_every_filter_against_csv(self):
        from collections import Counter
        roster = list(load_players().values())
        for key in ("role", "franchise"):
            counts = Counter(getattr(player, key) for player in roster)
            for value, count in counts.items():
                response = await self.client.get("/players", params={key: value})
                self.assertEqual(len(response.json()["players"]), count)
                self.assertTrue(all(p[key] == value for p in response.json()["players"]))

    async def test_error_hierarchy(self):
        from dugout.errors import DugoutError
        self.assertTrue(issubclass(InvalidTeamError, DugoutError))
        self.assertTrue(issubclass(PlayerNotFoundError, DugoutError))
