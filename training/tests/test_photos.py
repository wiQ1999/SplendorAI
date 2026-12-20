from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pytest
import torch
from splendor_photos.components import (
    CARD,
    CARDS,
    COVERED,
    FIRST_TOKEN,
    KINDS,
    NOT_A_TOKEN,
)
from splendor_photos.images import normalize

from splendor_training.photos import components
from splendor_training.photos.camera import aim
from splendor_training.photos.components import Components, StackPhoto
from splendor_training.photos.networks import CELL
from splendor_training.photos.samples import (
    UNKNOWN,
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


def test_card_under_another_one_is_covered(parts: Components) -> None:
    rng = np.random.default_rng(1)
    flats = [Flat(3, 0, 25, 0), Flat(60, 0, 0, 0, height=1), Flat(9, 0, -60, 0, 2)]
    camera = aim(np.zeros(3), 1.2, 0.0, 600.0, 0.0, 900.0, (800, 600))
    _, items = render(rng, parts, Layout(flats), camera, (800, 600))
    assert {item.face: item.kind for item in items} == {3: COVERED, 60: CARD, 9: CARD}
    hidden = next(item for item in items if item.kind == COVERED)
    assert hidden.corners[0, 1] < hidden.center[1] < hidden.corners.mean(axis=0)[1]


def test_whole_games_contain_covered_cards(parts: Components) -> None:
    kinds = {
        item.kind
        for seed in range(12)
        for item in random_scene(np.random.default_rng(seed), parts, (512, 512))[1]
    }
    assert kinds == set(range(KINDS))


def test_photographed_stack_becomes_a_sample(parts: Components) -> None:
    picture = np.full((200, 160, 3), 90, np.uint8)
    stacks = [StackPhoto(picture, count, 3) for count in range(1, 8)]
    rng = np.random.default_rng(4)
    colors = set[int]()
    for _ in range(40):
        image, count, color = counter_sample(rng, replace(parts, stacks=stacks))
        assert image.shape == (224, 224, 3)
        assert 0 <= int(count) < 7 or (int(count), int(color)) == (UNKNOWN, NOT_A_TOKEN)
        colors.add(int(color))
    assert {3, UNKNOWN, NOT_A_TOKEN} <= colors


def test_detector_target_points_back_at_corners(parts: Components) -> None:
    items = []
    seed = 0
    while not items:
        _, items = random_scene(np.random.default_rng(seed), parts, (512, 512))
        seed += 1
    centers, corners = detector_target(items, 512 // CELL)
    assert centers.shape[0] == KINDS
    item = items[-1]
    x, y = np.floor(item.center / CELL).astype(int)
    assert centers[item.kind, y, x] == 1
    found = corners[:, y, x].reshape(4, 2) + (np.array([x, y]) + 0.5) * CELL
    assert np.allclose(found, item.corners, atol=1e-3)


def test_training_and_the_app_prepare_images_alike(parts: Components) -> None:
    rng = np.random.default_rng(2)
    for image, *_ in (reader_sample(rng, parts), counter_sample(rng, parts)):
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
