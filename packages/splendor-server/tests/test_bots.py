from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from splendor_engine import Game, Network
from splendor_server import bots
from splendor_server.app import create_app
from splendor_server.schemas import Catalog, GameState
from splendor_server.settings import Iterations

FEW = Iterations(mcts=50, alphazero_quick=50, alphazero=50, alphazero_deep=50)


@pytest.mark.parametrize("kind", bots.available_kinds())
def test_every_listed_bot_can_play(kind: bots.BotKind) -> None:
    for players in (2, 3, 4):
        game = Game(players, seed=1)
        bot = bots.create_bot(kind, 1, FEW)
        for _ in range(3 * players):
            game.play(bot.rank(game)[0].move)


def test_catalog_lists_the_available_bots(tmp_path: Path) -> None:
    client = TestClient(create_app(tmp_path))
    catalog = Catalog.model_validate(client.get("/api/catalog").json())
    assert catalog.bots == bots.available_kinds()
    assert {"random", "greedy", "evolved", "mcts"} <= set(catalog.bots)


def test_app_works_without_trained_models(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(bots, "MODELS", tmp_path)
    bots.available_kinds.cache_clear()
    try:
        assert bots.available_kinds() == ["random", "greedy", "evolved", "mcts"]
        client = TestClient(create_app(tmp_path))
        seats = [{"name": "A", "kind": "human"}, {"name": "B", "kind": "mcts"}]
        response = client.post("/api/games", json={"seats": seats})
        assert GameState.model_validate(response.json()).legal_moves

        seats[1]["kind"] = "alphazero"
        response = client.post("/api/games", json={"seats": seats})
        assert response.status_code == 422
    finally:
        bots.available_kinds.cache_clear()


def test_outdated_model_is_rejected(tmp_path: Path) -> None:
    model = tmp_path / "model.safetensors"
    model.write_bytes(b"version https://git-lfs.github.com/spec/v1")
    with pytest.raises(ValueError, match="cannot be read"):
        Network(model)
