from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from splendor_server.app import create_app
from splendor_server.schemas import Catalog, GameState, Ticket


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    return TestClient(create_app(tmp_path))


def start(client: TestClient, *kinds: str) -> GameState:
    seats = [{"name": f"P{i}", "kind": kind} for i, kind in enumerate(kinds)]
    response = client.post("/api/games", json={"seats": seats})
    assert response.status_code == 201
    return GameState.model_validate(response.json())


def post(client: TestClient, state: GameState, move: str | None = None) -> GameState:
    url = f"/api/games/{state.id}"
    if move is None:
        response = client.post(f"{url}/bot-moves", json={"version": state.version})
        assert response.status_code == 200, response.text
        result = Ticket.model_validate(response.json()).result
        assert isinstance(result, GameState)
        return result
    body = {"version": state.version, "move": move}
    response = client.post(f"{url}/moves", json=body)
    assert response.status_code == 200, response.text
    return GameState.model_validate(response.json())


def test_catalog_lists_cards_and_nobles(client: TestClient) -> None:
    catalog = Catalog.model_validate(client.get("/api/catalog").json())
    assert (len(catalog.cards), len(catalog.nobles)) == (90, 10)


@pytest.mark.parametrize("bots", [1, 2, 3])
def test_game_with_bots_can_be_finished(client: TestClient, bots: int) -> None:
    state = start(client, "human", *["greedy"] * bots)
    while not state.is_over:
        if state.players[state.current_player].kind == "human":
            state = post(client, state, state.legal_moves[-1])
        else:
            assert state.legal_moves == []
            state = post(client, state)
    assert state.rewards is not None
    assert abs(sum(state.rewards) - 1) < 1e-6
    assert len(state.log) == state.version


def test_bad_requests_are_rejected_without_changing_the_game(
    client: TestClient,
) -> None:
    state = start(client, "human", "greedy")
    url = f"/api/games/{state.id}"
    cases = [
        ("moves", {"version": 0, "move": "take D"}, 422),
        ("moves", {"version": 0, "move": "buy 9/9"}, 422),
        ("moves", {"version": 0, "move": "buy hand/0"}, 422),
        ("moves", {"version": 5, "move": "take DSE"}, 409),
        ("bot-moves", {"version": 0}, 409),
    ]
    for path, body, status in cases:
        assert client.post(f"{url}/{path}", json=body).status_code == status
    assert GameState.model_validate(client.get(url).json()) == state
    assert client.get("/api/games/unknown").status_code == 404


def test_seat_count_is_validated(client: TestClient) -> None:
    for count in (1, 5):
        seats = [{"name": "A", "kind": "human"}] * count
        response = client.post("/api/games", json={"seats": seats})
        assert response.status_code == 422


def test_blind_reservation_is_hidden_from_other_humans(client: TestClient) -> None:
    state = start(client, "human", "human")
    state = post(client, state, "reserve 1/deck")
    assert state.viewer == 1
    assert state.players[0].reserved[0].card is None
    assert state.log[0].card is None
    state = post(client, state, "take DSE")
    assert state.viewer == 0
    assert state.players[0].reserved[0].card is not None
    assert state.log[0].card == state.players[0].reserved[0].card


def test_single_human_always_sees_own_hand(client: TestClient) -> None:
    state = post(client, start(client, "human", "greedy"), "reserve 2/deck")
    assert state.current_player == 1
    assert state.players[0].reserved[0].card is not None


def test_plan_is_given_to_the_person_at_the_screen(client: TestClient) -> None:
    state = start(client, "human", "greedy")
    assert state.plan is not None and state.plan.next is not None
    assert state.plan.next.move in state.legal_moves
    on_table = [card for row in state.table for card in row]
    assert [worth.card for worth in state.plan.cards] == on_table
    assert set(state.plan.wanted) <= set(on_table)

    # Cards can be judged while others move, but there is no move to suggest.
    state = post(client, state, "take DSE")
    assert state.plan is not None and state.plan.next is None

    assert start(client, "greedy", "human", "human").plan is None
