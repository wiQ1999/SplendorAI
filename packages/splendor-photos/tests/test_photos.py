from pathlib import Path

import cv2
import numpy as np
import pytest
from numpy.typing import NDArray
from splendor_photos import reader
from splendor_photos.components import (
    CARD,
    FACES,
    FIRST_BACK,
    FIRST_NOBLE,
    FIRST_TOKEN,
    KINDS,
    NOBLE,
)
from splendor_photos.images import (
    FACE_HEIGHT,
    FACE_WIDTH,
    STACK_SIZE,
    cut_stack,
    fit,
    straighten,
)
from splendor_photos.reader import Found, PhotoReader, arrange, decode


def card(face: int, x: float, y: float, upside_down: bool = False) -> Found:
    corners = np.array([[0, 0], [60, 0], [60, 90], [0, 90]], np.float32)
    if upside_down:
        corners = np.roll(corners, 2, axis=0)
    return Found(CARD, corners + np.array([x, y], np.float32), 1.0, face)


def test_straightens_a_card() -> None:
    photo = np.zeros((300, 300, 3), np.uint8)
    corners = np.array([[60, 40], [200, 70], [180, 260], [30, 230]], np.float32)
    cv2.fillConvexPoly(photo, corners.astype(np.int32), (255, 255, 255))
    cut = straighten(photo, corners)
    assert cut.shape == (FACE_HEIGHT, FACE_WIDTH, 3)
    assert cut[16:-16, 12:-12].min() > 200
    assert cut[:4].max() < 50


def test_cuts_out_what_reaches_outside_the_photo() -> None:
    photo = np.full((100, 100, 3), 255, np.uint8)
    corners = np.array([[80, 80], [140, 80], [140, 140], [80, 140]], np.float32)
    assert cut_stack(photo, corners).shape == (STACK_SIZE, STACK_SIZE, 3)
    assert straighten(photo, corners + 500).max() == 0


def test_fits_a_photo_for_the_detector() -> None:
    small, scale = fit(np.zeros((3000, 4000, 3), np.uint8), 1024)
    assert small.shape == (768, 1024, 3)
    assert abs(scale - 0.256) < 1e-6


def test_arranges_cards_in_rows_by_tier_and_place() -> None:
    tiers = [1] * 40 + [2] * 30 + [3] * 20
    found = [card(5, 200, 300), card(2, 100, 310), card(75, 100, 0)]
    found.append(card(FIRST_BACK, 0, 300))
    found.append(Found(FIRST_TOKEN, found[0].corners, 1.0))
    rows = arrange(found, tiers)
    assert rows == [[2, 5, None, None], [None] * 4, [75, None, None, None]]


def test_arranges_cards_photographed_from_the_other_side() -> None:
    found = [card(5, 200, 300, upside_down=True), card(2, 100, 300, upside_down=True)]
    assert arrange(found, [1] * 90)[0] == [5, 2, None, None]


def test_rejects_files_that_are_not_photos() -> None:
    with pytest.raises(ValueError, match="photo_format"):
        decode(b"not a photo")


class FindsWhite:
    """Stands in for the detector: everything white is one card."""

    def __init__(self) -> None:
        self.sides: list[int] = []

    def run(
        self, outputs: list[str] | None, inputs: dict[str, NDArray[np.float32]]
    ) -> list[NDArray[np.float32]]:
        image = inputs["images"][0, 0]
        rows, columns = np.nonzero(image > 0)
        low = np.array([columns.min(), rows.min()])
        high = np.array([columns.max(), rows.max()]) + 1
        self.sides.append(int(high[0] - low[0]))
        cells = (KINDS, image.shape[0] // 4, image.shape[1] // 4)
        centers = np.zeros(cells, np.float32)
        corners = np.zeros((8, *cells[1:]), np.float32)
        x, y = (low + high) // 8
        box = np.array([low, [high[0], low[1]], high, [low[0], high[1]]])
        centers[CARD, y, x] = 1
        corners[:, y, x] = (box - (np.array([x, y]) + 0.5) * 4).ravel()
        return [centers[None], corners[None]]


class FindsBoxes:
    """Stands in for the detector: boxes of one kind as tall as given."""

    def __init__(self, kind: int, boxes: list[tuple[int, int, int, int]]) -> None:
        self.kind = kind
        self.boxes = boxes

    def run(
        self, outputs: list[str] | None, inputs: dict[str, NDArray[np.float32]]
    ) -> list[NDArray[np.float32]]:
        cells = (KINDS, *(side // 4 for side in inputs["images"].shape[2:]))
        centers = np.zeros(cells, np.float32)
        corners = np.zeros((8, *cells[1:]), np.float32)
        for left, top, right, bottom in self.boxes:
            x, y = (left + right) // 8, (top + bottom) // 8
            box = np.array([[left, top], [right, top], [right, bottom], [left, bottom]])
            centers[self.kind, y, x] = 1
            corners[:, y, x] = (box - (np.array([x, y]) + 0.5) * 4).ravel()
        return [centers[None], corners[None]]


class Says:
    """Stands in for the reader and the counter."""

    def __init__(self, answer: int) -> None:
        self.answer = answer

    def run(
        self, outputs: list[str] | None, inputs: dict[str, NDArray[np.float32]]
    ) -> list[NDArray[np.float32]]:
        return [np.eye(FACES, dtype=np.float32)[[self.answer] * len(inputs["images"])]]


def read_boxes(
    monkeypatch: pytest.MonkeyPatch,
    kind: int,
    boxes: list[tuple[int, int, int, int]],
    answer: int,
) -> list[Found]:
    networks = {
        "detector": FindsBoxes(kind, boxes),
        "reader": Says(answer),
        "counter": Says(answer),
    }
    monkeypatch.setattr(reader, "_open", lambda path: networks[path.stem])  # pyright: ignore
    # The boxes fill the photo, so that it is searched only once.
    return PhotoReader(Path()).read(np.zeros((1024, 1024, 3), np.uint8))


def test_reads_a_noble_that_looked_like_a_card(monkeypatch: pytest.MonkeyPatch) -> None:
    found = read_boxes(monkeypatch, CARD, [(100, 100, 900, 900)], FIRST_NOBLE)
    assert [(spot.kind, spot.face) for spot in found] == [(NOBLE, FIRST_NOBLE)]


def test_counts_a_stack_found_twice_only_once(monkeypatch: pytest.MonkeyPatch) -> None:
    tall, low = (100, 100, 900, 900), (100, 100, 900, 600)
    assert len(read_boxes(monkeypatch, FIRST_TOKEN, [tall, low], 6)) == 1


def test_keeps_cards_that_lie_on_each_other(monkeypatch: pytest.MonkeyPatch) -> None:
    piled = [(200, 100, 800, 740), (200, 280, 800, 920)]
    assert len(read_boxes(monkeypatch, CARD, piled, 5)) == 2


def test_looks_closer_at_a_small_part_of_the_photo(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    detector = FindsWhite()
    networks = {"detector": detector, "reader": Says(5), "counter": Says(5)}
    monkeypatch.setattr(reader, "_open", lambda path: networks[path.stem])  # pyright: ignore
    photo = np.zeros((3000, 4000, 3), np.uint8)
    photo[2000:2180, 3000:3120] = 255
    found = PhotoReader(Path()).read(photo)
    assert [spot.face for spot in found] == [5]
    assert np.allclose(found[0].corners[0], [3000, 2000], atol=2)
    assert detector.sides[1] > 4 * detector.sides[0]
    assert detector.sides[1] < 1024 / 5
