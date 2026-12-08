"""FastAPI routes for the team builder, player pool and match reports."""

import logging
import json
from .twist import best_legal_xi
from dataclasses import asdict
from functools import lru_cache
from .points import team_match_points, team_season_points
from .report import build_report
from .season import load_deliveries
from .tally import player_roles
from collections import Counter
from pathlib import Path
from typing import Annotated

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .errors import InvalidTeamError, PlayerNotFoundError, RegistryError
from .loader import DATA, load_players, load_team, team_from_row
from .matches import match_paths, read_match, scorecard
from .models import Player, find_player
from .registry import RegisteredTeam, TeamRequest, read_registered, register_team
from .rules import MAX_CREDITS, MAX_FROM_ONE_FRANCHISE, ROLE_LIMITS, TEAM_SIZE

STATIC = Path(__file__).with_name("static")
log = logging.getLogger(__name__)


TeamIn = TeamRequest


def team_details(team: RegisteredTeam, pool):
    return dict(team_id=team.team_id, team_name=team.team_name, owner=team.owner,
                captain=team.captain_name, vice_captain=team.vice_captain_name,
                credits_used=team.credits_used, credits_left=team.credits_left,
                count_by_role=team.count_by_role, players=[asdict(pool[i]) for i in team.player_ids])


def create_app(registry: Path = DATA / "teams.json") -> FastAPI:
    """Create an isolated app so tests never change the user's teams."""
    pool = load_players()
    example = load_team(DATA / "my_team.csv", pool)
    if example is None:
        raise ValueError("my_team.csv needs a starting XI")
    example.validate()
    starter = example.to_dict()
    app = FastAPI(
        title="The Dugout API",
        version="1.0",
        docs_url=None,
        redoc_url=None,
        description="Build a PSL fantasy XI, register your team and explore match scores. "
        "Try Zeus Strikers in POST /teams.",
        openapi_tags=[
            {"name": tag}
            for tag in ("League", "Players", "Teams", "Franchises", "Matches")
        ],
    )
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.get("/", tags=["League"])
    def home():
        return {"message": "Welcome to The Dugout"}

    @app.get("/builder", include_in_schema=False)
    def builder():
        return FileResponse(STATIC / "index.html")

    @app.get("/docs", include_in_schema=False)
    def docs():
        return get_swagger_ui_html(
            openapi_url="/openapi.json",
            title="Dugout API • Swagger UI",
            swagger_js_url="/static/swagger/swagger-ui-bundle.js",
            swagger_css_url="/static/swagger/swagger-ui.css",
            swagger_favicon_url="/static/mark.svg",
            swagger_ui_parameters={
                "defaultModelsExpandDepth": -1,
                "validatorUrl": None,
            },
        )

    @app.get("/builder-config", include_in_schema=False)
    def config():
        return {
            "starter": starter,
            "limits": ROLE_LIMITS,
            "budget": MAX_CREDITS,
            "size": TEAM_SIZE,
            "club_limit": MAX_FROM_ONE_FRANCHISE,
        }

    @app.exception_handler(PlayerNotFoundError)
    async def missing_player(request: Request, exc: PlayerNotFoundError):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(InvalidTeamError)
    async def illegal_team(request: Request, exc: InvalidTeamError):
        return JSONResponse(status_code=400, content={"detail": {"message": "Invalid fantasy team", "problems": exc.problems}})

    @app.exception_handler(RegistryError)
    async def unavailable(request: Request, exc: RegistryError):
        log.error("Team file error", exc_info=exc)
        return JSONResponse(
            status_code=503,
            content={
                "detail": "Team storage unavailable. Check data/teams.json and folder permissions."
            },
        )

    @app.get("/health", tags=["League"], summary="Check the server and roster size")
    def health():
        return {"status": "ok", "players": len(pool), "teams": len(read_registered(registry))}

    @app.get("/player-count", tags=["League"], summary="Count all players")
    def player_count():
        return {"total_players": len(pool)}

    @app.get("/players", tags=["Players"], summary="Browse or filter the player pool")
    def get_players(
        role: str | None = None, franchise: str | None = None, q: str = ""
    ) -> dict:
        """Combine a role code, full franchise name and a partial player name or ID."""
        query = q.strip().casefold()
        found = [
            p
            for p in pool.values()
            if (not role or p.role == role.strip().upper())
            and (
                not franchise or p.franchise.casefold() == franchise.strip().casefold()
            )
            and (query in p.name.casefold() or query in p.player_id.casefold())
        ]

        return {"count": len(found), "players": found}

    @app.get(
        "/players/{player_id}",
        tags=["Players"],
        summary="Look up one player",
        responses={404: {"description": "Unknown player ID"}},
    )
    def get_player(player_id: str) -> Player:
        try:
            return find_player(pool, player_id)
        except PlayerNotFoundError:
            raise HTTPException(404, f"Player {player_id} not found") from None

    @app.post(
        "/teams",
        status_code=201,
        tags=["Teams"],
        summary="Validate and register a team",
        responses={
            400: {"description": "Selection violates league rules"},
            404: {"description": "Unknown player ID"},
            503: {"description": "Team storage unavailable"},
        },
    )
    def create_team(
        body: Annotated[
            TeamRequest,
            Body(
                openapi_examples={
                    "zeus": {"summary": "Zeus Strikers • 99 credits", "value": starter}
                }
            ),
        ],
    ) -> dict:
        team = team_from_row(body.model_dump(), pool)
        return team_details(register_team(team, registry), pool)

    @app.get("/teams", tags=["Teams"], summary="List registered teams")
    def list_teams() -> dict:
        rows = [dict(team_id=t.team_id, team_name=t.team_name, owner=t.owner,
                     credits_used=t.credits_used) for t in read_registered(registry)]
        return {"count": len(rows), "teams": rows}

    @app.get("/builder-teams", include_in_schema=False)
    def builder_teams() -> list[RegisteredTeam]:
        return read_registered(registry)

    @app.get(
        "/teams/{team_id}",
        tags=["Teams"],
        summary="Read a registered XI and its credits",
        responses={404: {"description": "Unknown team ID"}},
    )
    def get_team(team_id: int) -> dict:
        for team in read_registered(registry):
            if team.team_id == team_id:
                return team_details(team, pool)
        raise HTTPException(404, "Team not found")

    @app.get(
        "/franchises", tags=["Franchises"], summary="Count players in each franchise"
    )
    def franchise_counts() -> dict[str, int]:
        return dict(sorted(Counter(p.franchise for p in pool.values()).items()))

    @app.get(
        "/matches", tags=["Matches"], summary="View scorecards and leading batters"
    )
    def matches():
        return [scorecard(read_match(path)) for path in match_paths()]

    roles = player_roles(pool)

    games = [read_match(path) for path in match_paths()]

    def registered(team_id):
        for record in read_registered(registry):
            if record.team_id == team_id:
                return team_from_row(record.model_dump(), pool)
        raise HTTPException(404, "Team not found")

    @lru_cache(maxsize=1)
    def suggestion():
        try:
            return best_legal_xi(pool, games, roles)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.get("/twist", tags=["Season"])
    @app.get("/auto-pick", tags=["Season"])
    def twist():
        """Return the suggested XI in the exact format accepted by POST /teams."""
        return {k: suggestion()[k] for k in TeamRequest.model_fields}

    @app.get("/teams/{team_id}/suggest", tags=["Season"])
    def suggest_xi(team_id: int):
        """Compare a saved XI with the best legal XI over the same 12 matches."""
        team = registered(team_id)
        yours = team_season_points(team, games, roles)["total"]
        best = suggestion()
        return dict(team_id=team_id, your_points=yours, suggested_points=best["expected_points"],
                    points_left_on_the_table=round(best["expected_points"] - yours, 1),
                    suggestion=best)

    @app.get("/teams/{team_id}/points", tags=["Season"])
    def points(team_id: int):
        team = registered(team_id)
        result = team_season_points(team, games, roles)
        latest = team_match_points(team, games[-1], roles)["players"] if games else []
        return dict(team_id=team_id, team_name=team.team_name, owner=team.owner,
                    matches_played=len(games), total_points=result["total"],
                    per_match=result["per_match"], players=latest)

    @app.get("/season/report", tags=["Season"])
    def season_report():
        """Player totals from the historical deliveries CSV, highest points first."""
        report = build_report(load_deliveries(DATA / "deliveries.csv"), pool)
        return json.loads(report.to_json(orient="records"))

    return app


app = create_app()
