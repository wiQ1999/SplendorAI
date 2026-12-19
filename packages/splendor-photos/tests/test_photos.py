import cv2
import numpy as np
import pytest
from splendor_photos.components import CARD, FIRST_BACK, FIRST_TOKEN
from splendor_photos.images import (
    FACE_HEIGHT,
    FACE_WIDTH,
    STACK_SIZE,
    cut_stack,
    fit,
    straighten,
)
from splendor_photos.reader import Found, arrange, decode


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
