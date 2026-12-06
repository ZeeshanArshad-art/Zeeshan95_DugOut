"""FastAPI routes for the team builder, player pool and match reports."""

import logging
from .points import team_match_points, team_season_points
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


def team_details(team: RegisteredTeam):
    return dict(team_id=team.team_id, team_name=team.team_name, owner=team.owner,
                captain=team.captain_name, vice_captain=team.vice_captain_name,
                credits_used=team.credits_used, credits_left=team.credits_left,
                count_by_role=team.count_by_role)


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
        version="3.0",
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
        return {"status": "ok", "players": len(pool)}

    @app.get("/player-count", tags=["League"], summary="Count all players")
    def player_count():
        return {"total_players": len(pool)}

    @app.get("/players", tags=["Players"], summary="Browse or filter the player pool")
    def get_players(
        role: str | None = None, franchise: str | None = None, q: str = ""
    ) -> list[Player]:
        """Combine a role code, full franchise name and a partial player name or ID."""
        query = q.strip().casefold()
        return [
            p
            for p in pool.values()
            if (not role or p.role == role.strip().upper())
            and (
                not franchise or p.franchise.casefold() == franchise.strip().casefold()
            )
            and (query in p.name.casefold() or query in p.player_id.casefold())
        ]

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
        return team_details(register_team(team, registry))

    @app.get("/teams", tags=["Teams"], summary="List registered teams")
    def list_teams() -> list[dict]:
        return [team_details(team) for team in read_registered(registry)]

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
                return team_details(team)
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

    def season():
        return [read_match(path) for path in match_paths()]

    def registered(team_id):
        for record in read_registered(registry):
            if record.team_id == team_id:
                return team_from_row(record.model_dump(), pool)
        raise HTTPException(404, "Team not found")

    @app.get("/teams/{team_id}/points", tags=["Season"], summary="Season points for a registered team")
    def points(team_id: int):
        team = registered(team_id)
        games = season()
        result = team_season_points(team, games, roles)
        latest = team_match_points(team, games[-1], roles)["players"] if games else []
        return dict(team_id=team_id, team_name=team.team_name, owner=team.owner,
                    matches_played=len(games), total_points=result["total"],
                    per_match=result["per_match"], players=latest)

    return app


app = create_app()
