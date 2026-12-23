from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from splendor_server.app import create_app
from splendor_server.schemas import GameState, Hints, Ticket
from splendor_server.settings import Iterations, Settings

type Json = dict[str, object]

EMPTY_PLAYER: Json = {"tokens": [0] * 6, "cards": [], "reserved": [], "nobles": []}
TABLE = [[0, 1, 2, 3], [40, 41, 42, 43], [70, 71, 72, 73]]


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    settings = Settings(iterations=Iterations(hints=200))
    return TestClient(create_app(tmp_path, settings))


def position(*players: Json, current: int = 0) -> Json:
    return {
        "players": players or (EMPTY_PLAYER, EMPTY_PLAYER),
        "table": TABLE,
        "nobles": [0, 1, 2],
        "current_player": current,
        "round": 0,
    }


def start(client: TestClient, position: Json) -> GameState:
    body = {"names": ["Me", "Ann"], "advised": 0, "position": position}
    response = client.post("/api/tables", json=body)
    assert response.status_code == 201, response.text
    return GameState.model_validate(response.json())


def send(client: TestClient, state: GameState, path: str, **body: object) -> GameState:
    url = f"/api/games/{state.id}/{path}"
    method = "PUT" if path == "position" else "POST"
    response = client.request(method, url, json={"version": state.version, **body})
    assert response.status_code == 200, response.text
    return GameState.model_validate(response.json())


def ask(client: TestClient, state: GameState) -> Hints:
    url = f"/api/games/{state.id}/hints"
    response = client.post(url, json={"version": state.version})
    assert response.status_code == 200, response.text
    hints = Ticket.model_validate(response.json()).result
    assert isinstance(hints, Hints)
    return hints


def test_revealed_cards_are_entered_by_hand(client: TestClient) -> None:
    state = start(client, position())
    state = send(client, state, "moves", move="reserve 1/0")
    assert state.phase == "reveal"
    assert 4 in state.reveal_options and 1 not in state.reveal_options
    state = send(client, state, "reveal", card=4)
    assert state.table[0][0] == 4
    assert state.current_player == 1


def test_only_own_blind_reservation_is_revealed(client: TestClient) -> None:
    state = start(client, position())
    state = send(client, state, "moves", move="reserve 2/deck")
    assert state.phase == "reveal"
    state = send(client, state, "reveal", card=50)
    assert state.log[-1].card == 50
    assert state.players[0].reserved[0].card == 50

    state = send(client, state, "moves", move="reserve 1/deck")
    assert state.current_player == 0
    assert state.players[1].reserved[0].card is None


def test_unknown_card_is_identified_when_bought(client: TestClient) -> None:
    unknown = {"tier": 1, "card": None, "hidden": True}
    ann: Json = {**EMPTY_PLAYER, "tokens": [0, 0, 0, 3, 0, 0], "reserved": [unknown]}
    state = start(client, position(EMPTY_PLAYER, ann, current=1))
    assert 17 in state.purchase_options[0]  # costs 3 rubies
    assert 4 not in state.purchase_options[0]
    state = send(client, state, "moves", move="buy hand/0", card=17)
    assert state.players[1].cards == [17]
    assert state.log[-1].card == 17


def test_bought_card_may_have_an_unknown_cost(client: TestClient) -> None:
    covered = {"tier": 1, "bonus": 4, "points": 0}
    me: Json = {**EMPTY_PLAYER, "covered": [covered, covered]}
    state = start(client, position(me, EMPTY_PLAYER))
    assert state.players[0].cards == []
    assert len(state.players[0].covered) == 2
    assert state.players[0].bonuses == [0, 0, 0, 0, 2]
    state = send(client, state, "moves", move="reserve 1/0")
    assert set(range(32, 40)) - {36} <= set(state.reveal_options)


def test_every_change_can_be_undone(client: TestClient) -> None:
    first = start(client, position())
    assert not first.can_undo
    state = send(client, first, "moves", move="reserve 1/0")
    state = send(client, state, "reveal", card=4)
    state = send(client, state, "position", position=position(current=1))
    assert state.log[-1].move == "correct"
    for _ in range(3):
        state = send(client, state, "undo")
    ignored = {"version", "can_undo"}
    assert state.model_dump(exclude=ignored) == first.model_dump(exclude=ignored)
    url = f"/api/games/{state.id}/undo"
    assert client.post(url, json={"version": state.version}).status_code == 409


def test_failed_change_leaves_the_game_untouched(client: TestClient) -> None:
    state = start(client, position())
    url = f"/api/games/{state.id}"
    broken: dict[str, Any] = position()
    broken["table"] = [[0, 0, 2, 3], *TABLE[1:]]
    cases: list[tuple[str, str, Json]] = [
        ("POST", "moves", {"move": "take D"}),
        ("POST", "moves", {"move": "buy hand/0", "card": 5}),
        ("POST", "moves", {"move": "take DSE", "card": 5}),
        ("POST", "reveal", {"card": 5}),
        ("PUT", "position", {"position": broken}),
    ]
    for method, path, body in cases:
        body = {"version": state.version, **body}
        assert client.request(method, f"{url}/{path}", json=body).status_code == 422
    assert GameState.model_validate(client.get(url).json()) == state


def test_impossible_position_is_named(client: TestClient) -> None:
    rich: Json = {**EMPTY_PLAYER, "tokens": [4, 4, 4, 0, 0, 0]}
    body = {"names": ["A", "B"], "advised": 0, "position": position(rich, rich)}
    response = client.post("/api/tables", json=body)
    assert (response.status_code, response.json()["detail"]) == (422, "token_limit")


def test_hints_are_given_only_on_the_advised_turn(client: TestClient) -> None:
    state = start(client, position())
    hints = ask(client, state).hints
    assert len(hints) == 3
    assert all(hint.move in state.legal_moves for hint in hints)
    assert all(hint.win_chance is not None for hint in hints)

    state = send(client, state, "moves", move="take DSE")
    url = f"/api/games/{state.id}/hints"
    response = client.post(url, json={"version": state.version})
    assert response.status_code == 409


def test_hints_are_kept_until_the_position_changes(client: TestClient) -> None:
    state = start(client, position())
    first = ask(client, state)
    assert ask(client, state) == first
    state = send(client, state, "position", position=position())
    assert ask(client, state).version == state.version > first.version


def test_whole_game_can_be_recorded(client: TestClient) -> None:
    state = start(client, position())
    while not state.is_over:
        if state.phase == "reveal":
            state = send(client, state, "reveal", card=state.reveal_options[0])
        else:
            buys = [move for move in state.legal_moves if move.startswith("buy")]
            move = (buys or state.legal_moves)[len(state.log) % len(buys or [0])]
            state = send(client, state, "moves", move=move)
    assert state.rewards is not None
