from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from splendor_photos.components import CARD, FIRST_BACK, FIRST_NOBLE, FIRST_TOKEN, NOBLE
from splendor_photos.images import Image
from splendor_photos.reader import Found
from splendor_server import app as server
from splendor_server.app import create_app
from splendor_server.schemas import PhotoReading

CORNERS = np.array([[0, 0], [10, 0], [10, 20], [0, 20]], np.float32)


class FakeReader:
    """Sees the same things in every photo."""

    def read(self, _: Image) -> list[Found]:
        return [
            Found(CARD, CORNERS, 0.9, face=3),
            Found(CARD, CORNERS, 0.9, face=FIRST_BACK + 1),
            Found(NOBLE, CORNERS, 0.6, face=FIRST_NOBLE + 4),
            Found(FIRST_TOKEN + 5, CORNERS, 0.7, count=2),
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
    reading = PhotoReading.model_validate(response.json())
    assert (reading.width, reading.height) == (80, 60)
    parts = [(part.kind, part.id, part.count) for part in reading.parts]
    assert parts == [("card", 3, 1), ("back", 2, 1), ("noble", 4, 1), ("token", 5, 2)]
    assert reading.table[0] == [3, None, None, None]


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
