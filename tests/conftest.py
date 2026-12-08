"""Local fixtures for the practice suite. No Week 4 starter was supplied."""
import pytest
from fastapi.testclient import TestClient
from dugout.api import create_app
from dugout.loader import DATA, load_players, load_team
from dugout.matches import match_paths, read_match
from dugout.tally import player_roles
from dugout.report import build_report
from dugout.season import load_deliveries


@pytest.fixture
def pool():
    return load_players()


@pytest.fixture
def team(pool):
    return load_team(DATA / "my_team.csv", pool)


@pytest.fixture
def roles(pool):
    return player_roles(pool)


@pytest.fixture
def games():
    return [read_match(p) for p in match_paths()]


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "teams.json")) as session:
        yield session


@pytest.fixture
def history(pool):
    table = build_report(load_deliveries(DATA / "deliveries.csv"), pool)
    return dict(zip(table.player, table.total_points))
