"""Endless training samples, composed anew for every step."""

from collections.abc import Iterator
from dataclasses import dataclass

import cv2
import numpy as np
import torch
from numpy.typing import NDArray
from splendor_photos.components import FACES, FIRST_NOBLE, FIRST_TOKEN, KINDS, TOKENS
from splendor_photos.images import (
    FACE_HEIGHT,
    FACE_WIDTH,
    Image,
    Points,
    cut_stack,
    straighten,
)
from torch import Tensor
from torch.utils.data import IterableDataset

from splendor_training.photos.camera import Camera, aim
from splendor_training.photos.components import (
    CARD_SIZE,
    NOBLE_SIZE,
    TOKEN_RADIUS,
    Components,
)
from splendor_training.photos.effects import Random
from splendor_training.photos.networks import CELL
from splendor_training.photos.scenes import (
    Flat,
    Item,
    Layout,
    random_scene,
    random_stack,
    render,
)

type Sample = tuple[Tensor, ...]

_HOW_OFTEN = (0.26, 0.18, 0.16, 0.13, 0.1, 0.08, 0.09)
"""Stacks of 1 to 7 tokens. Players mostly have low ones."""


@dataclass
class Samples(IterableDataset[Sample]):
    """One of three kinds of samples: "detector", "reader" or "counter"."""

    network: str
    parts: Components
    seed: int

    def __iter__(self) -> Iterator[Sample]:
        worker = torch.utils.data.get_worker_info()
        cv2.setNumThreads(1)
        rng = np.random.default_rng([self.seed, worker.id if worker else 0])
        make = {
            "detector": detector_sample,
            "reader": reader_sample,
            "counter": counter_sample,
        }[self.network]
        while True:
            yield make(rng, self.parts)


def detector_sample(rng: Random, parts: Components, side: int = 768) -> Sample:
    photo, items = random_scene(rng, parts, (side, side))
    centers, corners = detector_target(items, side // CELL)
    return _tensor(photo), torch.from_numpy(centers), torch.from_numpy(corners)


def detector_target(
    items: list[Item], cells: int
) -> tuple[NDArray[np.float32], NDArray[np.float32]]:
    centers = np.zeros((KINDS, cells, cells), np.float32)
    corners = np.full((8, cells, cells), np.nan, np.float32)
    ys, xs = np.mgrid[:cells, :cells]
    for item in items:
        x, y = np.floor(item.corners.mean(axis=0) / CELL).astype(int)
        if not (0 <= x < cells and 0 <= y < cells):
            continue
        sides = item.corners.max(axis=0) - item.corners.min(axis=0)
        spread = max(float(sides.min()) / CELL / 8, 0.8)
        hill = np.exp(-((xs - x) ** 2 + (ys - y) ** 2) / (2 * spread**2))
        centers[item.kind] = np.maximum(centers[item.kind], hill)
        # Neighbours of the center learn the corners as well.
        for row in range(max(y - 1, 0), min(y + 2, cells)):
            for column in range(max(x - 1, 0), min(x + 2, cells)):
                cell = np.array([column + 0.5, row + 0.5]) * CELL
                corners[:, row, column] = (item.corners - cell).ravel()
        centers[item.kind, y, x] = 1
    return centers, corners


def reader_sample(rng: Random, parts: Components) -> Sample:
    """A card or noble as the detector would cut it out."""
    face = int(rng.integers(FACES))
    picture, corners = _photo_of(rng, parts, face)
    sides = np.linalg.norm(corners - np.roll(corners, 1, axis=0), axis=1)
    shaken = corners + rng.normal(0, rng.uniform(0, 0.05), (4, 2)) * sides.mean()
    cut = straighten(picture, shaken.astype(np.float32))
    if rng.random() < 0.15:
        _hide_corner(rng, cut)
    return _tensor(cut), torch.tensor(face)


def _photo_of(rng: Random, parts: Components, face: int) -> tuple[Image, Points]:
    real = NOBLE_SIZE if face >= FIRST_NOBLE else CARD_SIZE
    side = float(np.exp(rng.uniform(np.log(60), np.log(260))))
    size = (int(side * 2), int(side * 2))
    camera = aim(
        np.append(rng.normal(0, 5, 2), 0.0), np.radians(rng.uniform(28, 90)),
        rng.normal(0, 0.5), 700.0, rng.normal(0, 0.1), side / real[1] * 700, size,
    )  # fmt: skip
    layout = Layout([Flat(face, 0.0, 0.0, 0.0)])
    if rng.random() < 0.5:
        other = int(rng.integers(FACES))
        shift = real[1] + rng.uniform(1, 15)
        layout.flats.append(Flat(other, 0.0, rng.choice([-1, 1]) * shift, 0.0))
    photo, items = render(rng, parts, layout, camera, size)
    found = next((item for item in items if item.face == face), None)
    if found is None:
        return _photo_of(rng, parts, face)
    return photo, found.corners


def _hide_corner(rng: Random, cut: Image) -> None:
    """A token or finger that covers a part without numbers."""
    center = (FACE_WIDTH, int(rng.integers(FACE_HEIGHT // 3, FACE_HEIGHT)))
    color = rng.uniform(0, 255, 3).tolist()
    cv2.circle(cut, center, int(rng.integers(10, 45)), color, -1, cv2.LINE_AA)


def counter_sample(rng: Random, parts: Components) -> Sample:
    """A stack of tokens as the detector would cut it out."""
    count = int(rng.choice(len(_HOW_OFTEN), p=_HOW_OFTEN)) + 1
    layout = Layout(stacks=[random_stack(rng, int(rng.integers(TOKENS)), 0, 0, count)])
    for _ in range(int(rng.integers(0, 4))):
        angle = rng.uniform(0, 2 * np.pi)
        away = 2 * TOKEN_RADIUS * rng.uniform(1.02, 1.6)
        x, y = away * np.cos(angle), away * np.sin(angle)
        color, height = int(rng.integers(TOKENS)), int(rng.integers(1, 8))
        layout.stacks.append(random_stack(rng, color, x, y, height))
    for _ in range(int(rng.integers(0, 3))):
        x, y = rng.uniform(-110, 110, 2)
        angle = rng.uniform(-np.pi, np.pi)
        layout.flats.append(Flat(int(rng.integers(FACES)), x, y, angle))
    scale = float(np.exp(rng.uniform(np.log(1.8), np.log(6))))
    side = int(120 * scale)
    camera = _anywhere_in_view(rng, scale, side)
    photo, items = render(rng, parts, layout, camera, (side, side))
    middle = side / 2
    stacks = [item for item in items if item.kind >= FIRST_TOKEN]
    if not stacks:
        return counter_sample(rng, parts)
    item = min(
        stacks, key=lambda item: float(np.abs(item.corners.mean(axis=0) - middle).sum())
    )
    sides = item.corners.max(axis=0) - item.corners.min(axis=0)
    shake = rng.normal(0, 0.04, 2) * sides
    stretch = 1.03 + rng.normal(0, 0.06)
    center = item.corners.mean(axis=0)
    corners = (item.corners - center) * stretch + center + shake
    return _tensor(cut_stack(photo, corners.astype(np.float32))), torch.tensor(
        item.count - 1
    )


def _anywhere_in_view(rng: Random, scale: float, side: int) -> Camera:
    """Looks at the middle of the table, which may be far from a stack at zero.

    Away from the center of a photo stacks lean outwards. The result shows only
    a window around the stack, with about `scale` pixels per millimetre.
    """
    while True:
        distance = rng.uniform(300, 1100)
        focal = scale * distance
        longest = focal / rng.uniform(0.6, 1.6)
        reach = longest / scale / 2
        target = np.append(rng.uniform(-reach, reach, 2), 0.0)
        steep = rng.random() < 0.2
        elevation = np.radians(rng.uniform(65, 90) if steep else rng.uniform(28, 65))
        azimuth, roll = rng.uniform(-np.pi, np.pi), rng.normal(0, 0.15)
        long, short = int(longest), int(longest * 0.75)
        whole = (long, short) if rng.random() < 0.5 else (short, long)
        camera = aim(target, elevation, azimuth, distance, roll, focal, whole)
        to_stack = float(np.linalg.norm(camera.position))
        seen_from = np.degrees(np.arcsin(camera.position[2] / to_stack))
        x, y = camera.project(np.array([[0.0, 0.0, 8.0]]))[0]
        inside = 0 < x < whole[0] and 0 < y < whole[1]
        if inside and seen_from > 22 and 0.6 < to_stack / distance < 1.6:
            return camera.window(int(x - side / 2), int(y - side / 2))


def _tensor(image: Image) -> Tensor:
    return torch.from_numpy(image.copy())
