from ipaddress import ip_address
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from splendor_server import visitors
from splendor_server.app import create_app
from splendor_server.settings import GameLimits, Settings
from splendor_server.visitors import VISITOR_HEADER, GameLimit, TooManyGamesError

TUNNEL = "172.30.0.2"
SEATS = [{"name": "A", "kind": "human"}, {"name": "B", "kind": "human"}]


class Clock:
    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.now = 1000.0
        monkeypatch.setattr(visitors, "monotonic", lambda: self.now)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    return Clock(monkeypatch)


def create(limit: GameLimit, visitor: str | None) -> None:
    with limit.new_game(visitor):
        pass


def test_limit_passes_with_time(clock: Clock) -> None:
    limit = GameLimit(games=2, seconds=60)
    create(limit, "a")
    clock.now += 40
    create(limit, "a")
    with pytest.raises(TooManyGamesError) as error:
        create(limit, "a")
    assert error.value.seconds == 20
    create(limit, "b")

    clock.now += 20
    create(limit, "a")
    with pytest.raises(TooManyGamesError) as error:
        create(limit, "a")
    assert error.value.seconds == 40


def test_failed_game_does_not_count(clock: Clock) -> None:
    limit = GameLimit(games=1, seconds=60)
    for _ in range(3):
        with pytest.raises(ValueError), limit.new_game("a"):
            raise ValueError
    create(limit, "a")


def test_person_at_this_computer_is_not_limited() -> None:
    limit = GameLimit(games=1, seconds=60)
    for _ in range(5):
        create(limit, None)


def new_app(folder: Path, address: str) -> TestClient:
    limits = GameLimits(new_games=2, minutes=10, tunnel=ip_address(TUNNEL))
    settings = Settings(limits=limits)
    return TestClient(create_app(folder, settings), client=(address, 1234))


def status(client: TestClient, visitor: str | None = None) -> int:
    headers = {} if visitor is None else {VISITOR_HEADER: visitor}
    response = client.post("/api/games", json={"seats": SEATS}, headers=headers)
    return response.status_code


@pytest.mark.parametrize("proxy", ["127.0.0.1", "::1", TUNNEL])
def test_visitors_of_the_tunnel_are_told_apart(tmp_path: Path, proxy: str) -> None:
    client = new_app(tmp_path, proxy)
    assert [status(client, "203.0.113.5") for _ in range(3)] == [201, 201, 429]
    assert status(client, "203.0.113.6") == 201

    # Addresses of one IPv6 network belong to one visitor.
    network = [status(client, f"2001:db8:1:2::{i}") for i in range(3)]
    assert network == [201, 201, 429]
    assert status(client, "2001:db8:1:3::1") == 201


def test_only_this_computer_may_leave_visitors_unnamed(tmp_path: Path) -> None:
    client = new_app(tmp_path, "127.0.0.1")
    assert [status(client) for _ in range(4)] == [201] * 4
    client = new_app(tmp_path, TUNNEL)
    assert [status(client) for _ in range(3)] == [201, 201, 429]


@pytest.mark.parametrize("address", ["192.168.0.7", "172.30.0.3"])
def test_header_from_another_computer_is_ignored(tmp_path: Path, address: str) -> None:
    client = new_app(tmp_path, address)
    assert [status(client, f"203.0.113.{i}") for i in range(3)] == [201, 201, 429]


def test_limit_covers_tables_but_not_play(tmp_path: Path) -> None:
    client = new_app(tmp_path, "192.168.0.7")
    player = {"tokens": [0] * 6, "cards": [], "reserved": [], "nobles": []}
    table = [[0, 1, 2, 3], [40, 41, 42, 43], [70, 71, 72, 73]]
    position = {
        "players": [player, player],
        "table": table,
        "nobles": [0, 1, 2],
        "current_player": 0,
        "round": 0,
    }
    wrong = {"names": ["A", "B"], "advised": 0, "position": {**position, "nobles": []}}
    assert [client.post("/api/tables", json=wrong).status_code for _ in range(4)] == [
        422
    ] * 4

    right = {**wrong, "position": position}
    assert client.post("/api/tables", json=right).status_code == 201
    game = client.post("/api/games", json={"seats": SEATS}).json()
    refused = client.post("/api/tables", json=right)
    assert (refused.status_code, refused.json()) == (429, {"detail": "too_many_games"})
    assert 590 < int(refused.headers["Retry-After"]) <= 600

    move = {"version": 0, "move": "take DSE"}
    assert client.post(f"/api/games/{game['id']}/moves", json=move).status_code == 200
