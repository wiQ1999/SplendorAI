from pathlib import Path

import cv2
import numpy as np
import pytest
import torch
from splendor_photos.components import CARD, CARDS, FIRST_TOKEN, KINDS
from splendor_photos.images import normalize

from splendor_training.photos import components
from splendor_training.photos.camera import aim
from splendor_training.photos.components import Components
from splendor_training.photos.networks import CELL
from splendor_training.photos.samples import (
    counter_sample,
    detector_target,
    reader_sample,
)
from splendor_training.photos.scenes import (
    Flat,
    Layout,
    random_scene,
    random_stack,
    render,
)
from splendor_training.photos.sheets import cut_sheet
from splendor_training.photos.train import to_input


@pytest.fixture(scope="module")
def parts() -> Components:
    return components.stand_ins()


def test_parts_survive_saving(parts: Components, tmp_path: Path) -> None:
    components.save(parts, tmp_path)
    loaded = components.load(tmp_path)
    assert len(loaded.cards) == CARDS
    assert np.array_equal(loaded.cards[7], parts.cards[7])


def test_cards_of_one_color_and_tier_differ_only_in_numbers(parts: Components) -> None:
    middle = np.s_[100:200, 100:300]
    assert np.array_equal(parts.cards[0][middle], parts.cards[1][middle])
    assert not np.array_equal(parts.cards[0], parts.cards[1])


def test_camera_above_the_table_keeps_proportions() -> None:
    camera = aim(np.zeros(3), np.pi / 2, 0.0, 500.0, 0.0, 1000.0, (800, 600))
    points = np.array([[0.0, 0, 0], [100, 0, 0], [0, 100, 0]])
    expected = [[400, 300], [600, 300], [400, 100]]
    assert np.allclose(camera.project(points), expected, atol=1e-3)


def test_scene_labels_what_is_visible(parts: Components) -> None:
    rng = np.random.default_rng(1)
    flats = [Flat(3, 0, 0, 0), Flat(60, 2, 2, 0, height=1), Flat(9, 90, 0, 0)]
    layout = Layout(flats, [random_stack(rng, 2, -80, 0, 5)])
    camera = aim(np.zeros(3), 1.0, 0.0, 600.0, 0.0, 900.0, (800, 600))
    photo, items = render(rng, parts, layout, camera, (800, 600))
    assert photo.shape == (600, 800, 3)
    assert {item.face for item in items if item.kind == CARD} == {60, 9}
    assert [i.count for i in items if i.kind == FIRST_TOKEN + 2] == [5]


def test_detector_target_points_back_at_corners(parts: Components) -> None:
    items = []
    seed = 0
    while not items:
        _, items = random_scene(np.random.default_rng(seed), parts, (512, 512))
        seed += 1
    centers, corners = detector_target(items, 512 // CELL)
    assert centers.shape[0] == KINDS
    item = items[-1]
    x, y = np.floor(item.corners.mean(axis=0) / CELL).astype(int)
    assert centers[item.kind, y, x] == 1
    found = corners[:, y, x].reshape(4, 2) + (np.array([x, y]) + 0.5) * CELL
    assert np.allclose(found, item.corners, atol=1e-3)


def test_training_and_the_app_prepare_images_alike(parts: Components) -> None:
    rng = np.random.default_rng(2)
    for image, _ in (reader_sample(rng, parts), counter_sample(rng, parts)):
        prepared = to_input(image[None])[0]
        assert torch.allclose(
            prepared, torch.from_numpy(normalize(image.numpy())), atol=1e-4
        )


def test_cuts_parts_out_of_a_sheet(parts: Components) -> None:
    chosen = [5, 18, 33, 50, 71, 88]
    sheet = np.full((1100, 1300, 3), (40, 110, 70), np.uint8)
    for i, card in enumerate(chosen):
        top, left = 60 + i // 3 * 520, 80 + i % 3 * 400
        sheet[top : top + 440, left : left + 315] = parts.cards[card]
    found = cut_sheet(sheet)
    assert len(found) == len(chosen)
    for picture, card in zip(found, chosen, strict=True):
        same_size = cv2.resize(picture, (315, 440))
        assert np.abs(same_size.astype(int) - parts.cards[card]).mean() < 12
