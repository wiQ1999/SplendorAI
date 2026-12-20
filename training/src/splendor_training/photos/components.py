"""Flat pictures of the parts of the game, from which scenes are composed."""

import json
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
from splendor_photos.components import BACKS, CARDS, NOBLES, TOKENS
from splendor_photos.images import Image

from splendor_training import lab

PIXELS_PER_MM = 5
CARD_SIZE = (63.0, 88.0)
NOBLE_SIZE = (60.0, 60.0)
TOKEN_RADIUS = 21.4
TOKEN_THICKNESS = 3.35
"""The height of a stack says how many tokens it has, so this must match the game."""
_SIZES = {
    "cards": CARD_SIZE,
    "backs": CARD_SIZE,
    "nobles": NOBLE_SIZE,
    "tokens": (2 * TOKEN_RADIUS, 2 * TOKEN_RADIUS),
}
GEMS = ("diamond", "sapphire", "emerald", "ruby", "onyx", "gold")
_COUNTS = {"cards": CARDS, "backs": BACKS, "nobles": NOBLES, "tokens": TOKENS}
# Diamond, sapphire, emerald, ruby, onyx and gold, as blue, green and red.
_COLORS = [
    (235, 235, 235), (170, 80, 30), (80, 140, 30),
    (45, 35, 190), (45, 45, 50), (50, 190, 235),
]  # fmt: skip


@dataclass(frozen=True)
class StackPhoto:
    """A photographed stack in the middle of a picture twice as large."""

    picture: Image
    count: int
    color: int

    @property
    def width(self) -> float:
        return self.picture.shape[1] / 2

    @property
    def height(self) -> float:
        return self.picture.shape[0] / 2


@dataclass(frozen=True)
class Components:
    cards: list[Image]
    backs: list[Image]
    nobles: list[Image]
    tokens: list[Image]
    surfaces: list[Image] = field(default_factory=list[Image])
    """Photos of empty tables, used next to invented ones."""
    surroundings: list[Image] = field(default_factory=list[Image])
    """Photos of what can be seen behind the table."""
    stacks: list[StackPhoto] = field(default_factory=list[StackPhoto])

    @property
    def faces(self) -> list[Image]:
        """In the order in which the reader numbers them."""
        return self.cards + self.backs + self.nobles


def load(folder: Path) -> Components:
    """Reads pictures named `cards/00.png`, `nobles/00.png` and so on.

    The folders `surfaces` and `surroundings` are optional and hold any pictures.
    So is `stacks`, with names like `5_ruby_1.jpg` that begin
    with the number of tokens and their color.
    """
    pictures = {
        name: [_read(folder / name / f"{i:02}.png", name) for i in range(count)]
        for name, count in _COUNTS.items()
    }
    scenery = {
        name: [_open(path) for path in sorted((folder / name).glob("*"))]
        for name in ("surfaces", "surroundings")
    }
    stacks = [
        StackPhoto(_open(path), int(path.name[0]), GEMS.index(path.name.split("_")[1]))
        for path in sorted((folder / "stacks").glob("*"))
    ]
    return Components(**pictures, **scenery, stacks=stacks)


def save(components: Components, folder: Path) -> None:
    for name in _COUNTS:
        (folder / name).mkdir(parents=True, exist_ok=True)
        pictures: list[Image] = getattr(components, name)
        for i, picture in enumerate(pictures):
            _, data = cv2.imencode(".png", picture)
            (folder / name / f"{i:02}.png").write_bytes(data.tobytes())


def _open(path: Path) -> Image:
    data = np.frombuffer(path.read_bytes(), np.uint8)
    picture = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if picture is None:
        raise ValueError(f"{path} is not a picture")
    return picture.astype(np.uint8)


def _read(path: Path, name: str) -> Image:
    size = [round(side * PIXELS_PER_MM) for side in _SIZES[name]]
    return cv2.resize(_open(path), size, interpolation=cv2.INTER_AREA).astype(np.uint8)


def stand_ins() -> Components:
    """Invented artwork with the layout of real cards, for tests without photos.

    Cards of one tier and color share their artwork, as many real ones do,
    so only the printed numbers tell them apart.
    """
    catalog = json.loads(lab.run("catalog"))
    return Components(
        cards=[_draw_card(**card) for card in catalog["cards"]],
        backs=[_draw_back(tier) for tier in range(BACKS)],
        nobles=[_draw_noble(i, r) for i, r in enumerate(catalog["nobles"])],
        tokens=[_draw_token(color) for color in range(TOKENS)],
    )


def _art(seed: int, size: tuple[float, float], tint: tuple[int, int, int]) -> Image:
    rng = np.random.default_rng(seed)
    width, height = (round(side * PIXELS_PER_MM) for side in size)
    coarse = rng.integers(40, 200, (6, 5, 3)).astype(np.float32)
    coarse = 0.6 * coarse + 0.4 * np.array(tint, np.float32)
    picture = cv2.resize(coarse, (width, height), interpolation=cv2.INTER_CUBIC)
    picture = np.clip(picture, 0, 255).astype(np.uint8)
    for _ in range(12):
        corners = rng.integers(0, [width, height], (3, 2)).astype(np.int32)
        color = [int(c) for c in rng.integers(30, 220, 3)]
        shape = picture.copy()
        cv2.fillPoly(shape, [corners], color, cv2.LINE_AA)
        picture = cv2.addWeighted(picture, 0.6, shape, 0.4, 0).astype(np.uint8)
    return picture


def _draw_card(tier: int, bonus: int, points: int, cost: list[int]) -> Image:
    picture = _art(100 * tier + bonus, CARD_SIZE, _COLORS[bonus])
    height, width = picture.shape[:2]
    strip = picture[: height // 5]
    strip[:] = (strip * 0.4 + 255 * 0.6).astype(np.uint8)
    if points:
        _write(picture, str(points), (48, 46), 2.4, 7)
    cv2.circle(picture, (width - 48, 44), 30, _COLORS[bonus], -1, cv2.LINE_AA)
    cv2.circle(picture, (width - 48, 44), 30, (255, 255, 255), 3, cv2.LINE_AA)
    row = height - 36
    for color, amount in enumerate(cost):
        if amount:
            cv2.circle(picture, (38, row), 27, _COLORS[color], -1, cv2.LINE_AA)
            cv2.circle(picture, (38, row), 27, (255, 255, 255), 2, cv2.LINE_AA)
            _write(picture, str(amount), (38, row), 1.3, 4)
            row -= 60
    return _with_border(picture)


def _draw_noble(index: int, requirement: list[int]) -> Image:
    picture = _art(1000 + index, NOBLE_SIZE, (150, 150, 150))
    height, width = picture.shape[:2]
    strip = picture[:, : width // 4]
    strip[:] = (strip * 0.4 + 255 * 0.6).astype(np.uint8)
    _write(picture, "3", (38, 40), 2.0, 6)
    row = height - 34
    for color, amount in enumerate(requirement):
        if amount:
            box = (18, row - 22, 40, 44)
            cv2.rectangle(picture, box, _COLORS[color], -1)
            _write(picture, str(amount), (38, row), 1.2, 4)
            row -= 54
    return _with_border(picture)


def _draw_back(tier: int) -> Image:
    tints = [(70, 120, 60), (60, 170, 200), (150, 90, 50)]
    picture = _art(2000 + tier, CARD_SIZE, tints[tier])
    picture = cv2.addWeighted(
        picture, 0.3, np.full_like(picture, tints[tier]), 0.7, 0
    ).astype(np.uint8)
    height, width = picture.shape[:2]
    for dot in range(tier + 1):
        center = (width // 2 + 44 * dot - 22 * tier, height - 60)
        cv2.circle(picture, center, 14, (255, 255, 255), -1, cv2.LINE_AA)
    _write(picture, "S", (width // 2, height // 2 - 20), 4, 12)
    return _with_border(picture)


def _draw_token(color: int) -> Image:
    side = round(2 * TOKEN_RADIUS * PIXELS_PER_MM)
    picture = np.full((side, side, 3), _COLORS[color], np.uint8)
    middle = side // 2
    cv2.circle(picture, (middle, middle), round(side * 0.36), (210, 215, 220), -1)
    sides = color + 3
    angles = np.arange(sides) * 2 * np.pi / sides
    gem = middle + side * 0.24 * np.stack([np.sin(angles), -np.cos(angles)], 1)
    cv2.fillPoly(picture, [gem.astype(np.int32)], _COLORS[color], cv2.LINE_AA)
    return picture


def _with_border(picture: Image) -> Image:
    height, width = picture.shape[:2]
    cv2.rectangle(picture, (0, 0, width, height), (250, 250, 250), 10)
    return picture


def _write(
    picture: Image, words: str, center: tuple[int, int], size: float, weight: int
) -> None:
    font = cv2.FONT_HERSHEY_SIMPLEX
    (width, height), _ = cv2.getTextSize(words, font, size, weight)
    origin = (center[0] - width // 2, center[1] + height // 2)
    for color, extra in (((20, 20, 20), 6), ((255, 255, 255), 0)):
        cv2.putText(
            picture, words, origin, font, size, color, weight + extra, cv2.LINE_AA
        )
