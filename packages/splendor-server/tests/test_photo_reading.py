from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from splendor_photos.components import (
    CARD,
    COVERED,
    FIRST_BACK,
    FIRST_NOBLE,
    FIRST_TOKEN,
    NOBLE,
)
from splendor_photos.images import Image
from splendor_photos.reader import Found
from splendor_server import app as server
from splendor_server.app import create_app
from splendor_server.schemas import (
    MapRequest,
    PhotoPart,
    PhotoReading,
    TableMap,
    Ticket,
)

CORNERS = np.array([[0, 0], [10, 0], [10, 20], [0, 20]], np.float32)


class FakeReader:
    """Sees the same things in every photo."""

    def read(self, _: Image) -> list[Found]:
        return [
            Found(CARD, CORNERS, 0.9, face=3),
            Found(CARD, CORNERS, 0.9, face=FIRST_BACK + 1),
            Found(NOBLE, CORNERS, 0.6, face=FIRST_NOBLE + 4),
            Found(COVERED, CORNERS, 0.8, face=16),
            Found(FIRST_TOKEN + 5, CORNERS, 0.7, count=2, counts=(0.3, 0.7)),
        ]


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    return TestClient(create_app(tmp_path))


def photo() -> bytes:
    _, data = cv2.imencode(".jpg", np.zeros((60, 80, 3), np.uint8))
    return data.tobytes()


def test_describes_what_a_photo_shows(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(server, "photo_reader", FakeReader)
    assert client.get("/api/catalog").json()["reads_photos"] is True
    response = client.post("/api/photos", content=photo())
    reading = Ticket.model_validate(response.json()).result
    assert isinstance(reading, PhotoReading)
    assert (reading.width, reading.height) == (80, 60)
    parts = [(part.kind, part.id, part.count) for part in reading.parts]
    assert parts == [
        ("card", 3, 1),
        ("back", 2, 1),
        ("noble", 4, 1),
        ("covered", 16, 1),
        ("token", 5, 2),
    ]


def card(number: int, x: float, y: float) -> PhotoPart:
    corners = [(x, y), (x + 63, y), (x + 63, y + 88), (x, y + 88)]
    return PhotoPart(
        kind="card", id=number, count=1, counts=[], certainty=0.9, corners=corners
    )


def test_joins_photos_into_a_map(client: TestClient) -> None:
    board = [
        card([0, 40, 70][row] + slot, 70 * slot, 300 - 100 * row)
        for row in range(3)
        for slot in range(4)
    ]
    left, right = [*board[:10], card(20, 70, 500)], board[2:]
    photos = [PhotoReading(width=600, height=800, parts=p) for p in (left, right)]
    request = MapRequest(photos=photos, players=2)
    response = client.post("/api/photos/map", json=request.model_dump())
    table = TableMap.model_validate(response.json())
    assert len(table.parts) == 13
    slots = {part.id: part.slot for part in table.parts}
    assert (slots[0], slots[43], slots[70]) == ((0, 0), (1, 3), (2, 0))
    owned = next(part for part in table.parts if part.id == 20)
    assert (owned.owner, owned.slot, owned.places[1]) == (0, None, None)
    assert 270 < table.width < 280


def test_rejects_other_files(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(server, "photo_reader", FakeReader)
    response = client.post("/api/photos", content=b"text")
    assert (response.status_code, response.json()["detail"]) == (422, "photo_format")


def test_works_without_networks(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(server, "photo_reader", lambda: None)
    assert client.get("/api/catalog").json()["reads_photos"] is False
    assert client.post("/api/photos", content=photo()).status_code == 404
