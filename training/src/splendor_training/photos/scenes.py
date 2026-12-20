"""Composes photos of invented tables from pictures of the parts of the game."""

from dataclasses import dataclass, field, replace

import cv2
import numpy as np
from splendor_photos.components import (
    BACKS,
    CARD,
    CARDS,
    COVERED,
    FIRST_BACK,
    FIRST_NOBLE,
    FIRST_TOKEN,
    NOBLE,
    NOBLES,
    TALLEST_STACK,
    TOKENS,
)
from splendor_photos.images import Image, Points

from splendor_training.photos.camera import Camera, Vectors, aim
from splendor_training.photos.components import (
    CARD_SIZE,
    NOBLE_SIZE,
    TOKEN_RADIUS,
    TOKEN_THICKNESS,
    Components,
)
from splendor_training.photos.effects import (
    Random,
    photograph,
    random_part,
    table_surface,
)

_CARD_THICKNESS = 0.4
_LEAST_VISIBLE = 0.45
_WHOLE_CARD = 0.6
"""A card of which less can be seen counts as covered."""
_TOP = 16.0
"""The part of a card, in millimetres, with its points and gem."""
_CORNER_RADIUS = 3.0
_SEGMENTS = 40
_SHARP = 2
"""Stacks are drawn this many times larger and then reduced, for smooth edges."""
_HIDDEN_SHIFT = 1.0
"""A token shifted less than this, in millimetres, hides the one below it."""
_COLUMN = (0.25, 0.25, 0.2, 0.15, 0.1, 0.05)
"""How often a column has 1 to 6 cards."""


@dataclass(frozen=True)
class Item:
    """Something to find in a photo."""

    kind: int
    corners: Points
    """Of the card itself, or of the box around a stack, from the top left."""
    center: Points
    """A point in view by which the detector finds it."""
    face: int = -1
    count: int = 1


@dataclass(frozen=True)
class Flat:
    face: int
    x: float
    y: float
    angle: float
    height: float = 0.0


@dataclass(frozen=True)
class Stack:
    color: int
    centers: Vectors
    """Center of each token, from the bottom: x, y and height of its lower side."""
    thickness: float


@dataclass
class Layout:
    flats: list[Flat] = field(default_factory=list[Flat])
    stacks: list[Stack] = field(default_factory=list[Stack])

    def add(self, other: "Layout", x: float, y: float, angle: float) -> None:
        """Places another layout, turned around its own center."""
        cos, sin = np.cos(angle), np.sin(angle)
        turn = np.array([[cos, -sin], [sin, cos]])
        for flat in other.flats:
            place = turn @ [flat.x, flat.y] + [x, y]
            self.flats.append(
                replace(flat, x=place[0], y=place[1], angle=flat.angle + angle)
            )
        for stack in other.stacks:
            centers = stack.centers.copy()
            centers[:, :2] = centers[:, :2] @ turn.T + [x, y]
            self.stacks.append(replace(stack, centers=centers))


type _Block = tuple[Layout, tuple[float, float]]
"""Things that lie together, around zero, with their width and depth."""


@dataclass
class Painter:
    camera: Camera
    canvas: Image
    owners: np.ndarray[tuple[int, int], np.dtype[np.int16]]
    """Which item each pixel shows, counted from 1."""
    drawn: dict[int, int] = field(default_factory=dict[int, int])

    def cover(self, left: int, top: int, part: Image, alpha: Image, item: int) -> None:
        """Puts a picture on the canvas. The item 0 hides others without a label."""
        height, width = alpha.shape
        x0, y0 = max(left, 0), max(top, 0)
        x1 = min(left + width, self.canvas.shape[1])
        y1 = min(top + height, self.canvas.shape[0])
        solid = alpha > 127
        self.drawn[item] = int(solid.sum())
        if x1 <= x0 or y1 <= y0:
            return
        inside = np.s_[y0 - top : y1 - top, x0 - left : x1 - left]
        target = np.s_[y0:y1, x0:x1]
        weight = alpha[inside][..., None].astype(np.float32) / 255
        mixed = self.canvas[target] * (1 - weight) + part[inside] * weight
        self.canvas[target] = mixed.astype(np.uint8)
        self.owners[target][solid[inside]] = item

    def visible(self, item: int) -> float:
        return int((self.owners == item).sum()) / max(self.drawn.get(item, 0), 1)


def random_scene(
    rng: Random, parts: Components, size: tuple[int, int]
) -> tuple[Image, list[Item]]:
    """A photo of a whole game, of a part of it, or of scattered things."""
    kind = rng.choice(
        ["game", "table", "player", "scattered"], p=[0.5, 0.15, 0.2, 0.15]
    )
    faces = [int(face) for face in rng.permutation(CARDS)]
    middle = (0.0, 0.0)
    match kind:
        case "game":
            layout, extent = _whole_game(rng, faces)
            if rng.random() < 0.35:
                middle = (
                    rng.uniform(-0.3, 0.3) * extent,
                    rng.uniform(-0.3, 0.3) * extent,
                )
                extent *= rng.uniform(0.35, 0.7)
        case "table":
            layout, (width, _) = _shared_table(rng, faces)
            extent = width + 130
        case "player":
            layout, (width, depth) = _player_area(rng, faces)
            extent = max(width, depth) + 60
        case _:
            layout, extent = _scattered(rng)
    camera = random_camera(rng, extent, size, middle)
    return render(rng, parts, layout, camera, size)


def random_camera(
    rng: Random,
    extent: float,
    size: tuple[int, int],
    middle: tuple[float, float] = (0.0, 0.0),
) -> Camera:
    """Frames an area of the given width in millimetres, from one side of the table."""
    steep = rng.random() < 0.25
    elevation = np.radians(rng.uniform(70, 90) if steep else rng.uniform(28, 72))
    side = int(rng.choice(4, p=[0.5, 0.2, 0.15, 0.15])) * np.pi / 2
    azimuth = side + rng.normal(0, 0.3)
    longest = max(size)
    focal = longest * rng.uniform(0.75, 1.6)
    distance = extent * focal / longest * rng.uniform(0.8, 1.3)
    target = np.append(middle + rng.normal(0, extent * 0.05, 2), 0.0)
    roll = rng.normal(0, 0.06)
    return aim(target, elevation, azimuth, distance, roll, focal, size)


def render(
    rng: Random,
    parts: Components,
    layout: Layout,
    camera: Camera,
    size: tuple[int, int],
) -> tuple[Image, list[Item]]:
    width, height = size
    canvas = _background(rng, parts, camera, size)
    painter = Painter(camera, canvas, np.zeros((height, width), np.int16))
    items: list[Item] = []
    _scatter_clutter(rng, painter)

    for flat in sorted(layout.flats, key=lambda flat: flat.height):
        corners = _draw_flat(painter, parts, flat, len(items) + 1)
        kind = NOBLE if flat.face >= FIRST_NOBLE else CARD
        items.append(Item(kind, corners, _middle(corners), face=flat.face))

    _cast_shadows(rng, painter, layout.stacks)
    towards = [
        float(np.linalg.norm(camera.position - stack.centers[0]))
        for stack in layout.stacks
    ]
    for i in np.argsort(towards)[::-1]:
        stack = layout.stacks[i]
        corners = _draw_stack(rng, painter, parts, stack, len(items) + 1)
        kind, count = FIRST_TOKEN + stack.color, len(stack.centers)
        items.append(Item(kind, corners, _middle(corners), count=count))

    found = [_as_seen(painter, number, item) for number, item in enumerate(items, 1)]
    return photograph(painter.canvas, rng), [item for item in found if item]


def _as_seen(painter: Painter, number: int, item: Item) -> Item | None:
    """What can be told about an item from the part of it that is in view."""
    height, width = painter.owners.shape
    visible = painter.visible(number)
    if item.kind != CARD or visible >= _WHOLE_CARD:
        enough = visible >= _LEAST_VISIBLE and _is_inside(item.corners, (width, height))
        return item if enough else None
    corners = item.corners
    top = corners.copy()
    top[2:] = corners[[1, 0]] + (corners[2:] - corners[[1, 0]]) * _TOP / CARD_SIZE[1]
    shape = np.zeros((height, width), np.uint8)
    if item.face < FIRST_BACK:
        if not _is_inside(top, (width, height)):
            return None
        cv2.fillConvexPoly(shape, np.round(top).astype(np.int32), 255)
        of_top = painter.owners[shape > 0] == number
        if of_top.size == 0 or of_top.mean() < 0.8:
            return None
    elif visible < 0.2:
        return None
    ys, xs = np.nonzero(painter.owners == number)
    center = np.array([xs.mean(), ys.mean()], np.float32) + 0.5
    return replace(item, kind=COVERED, center=center)


def _middle(corners: Points) -> Points:
    return corners.mean(axis=0).astype(np.float32)


def random_stack(rng: Random, color: int, x: float, y: float, count: int) -> Stack:
    """A neat, crooked or leaning stack, or one put together from two."""
    thickness = TOKEN_THICKNESS * rng.uniform(0.95, 1.05)
    crooked = rng.normal(0, rng.choice([0.4, 1.2, 2.5]), (count, 2))
    lean = np.arange(count)[:, None] * rng.normal(0, rng.choice([0.0, 0.5, 1.5]), 2)
    places = np.array([x, y]) + crooked + lean
    if count > 1 and rng.random() < 0.25:
        places[int(rng.integers(1, count)) :] += rng.normal(0, 7, 2)
    heights = np.arange(count)[:, None] * thickness
    centers = np.hstack([places, heights]).astype(np.float64)
    return Stack(color, centers, thickness)


def _whole_game(rng: Random, faces: list[int]) -> tuple[Layout, float]:
    """The shared table with the things of 1 to 4 players around it."""
    layout, (width, depth) = _shared_table(rng, faces)
    reach = [depth / 2, width / 2, depth / 2, width / 2]
    sides = rng.permutation(4)[: int(rng.integers(1, 5))]
    for side in sides:
        area, (area_width, area_depth) = _player_area(rng, faces)
        turn = side * np.pi / 2 + rng.normal(0, 0.08)
        away = reach[side] + area_depth / 2 + rng.uniform(5, 60)
        along = rng.normal(0, 0.2) * max(width - area_width, 80)
        x = np.sin(side * np.pi / 2) * away + np.cos(side * np.pi / 2) * along
        y = -np.cos(side * np.pi / 2) * away + np.sin(side * np.pi / 2) * along
        layout.add(area, x, y, turn)
        reach[side] += area_depth + 30
    return layout, max(reach[0] + reach[2], reach[1] + reach[3]) * 0.95


def _shared_table(rng: Random, faces: list[int]) -> tuple[Layout, tuple[float, float]]:
    """Three rows of cards with decks, nobles above and the bank at any side."""
    layout = Layout()
    gap_x, gap_y = rng.uniform(2, 24), rng.uniform(2, 24)
    step_x, step_y = CARD_SIZE[0] + gap_x, CARD_SIZE[1] + gap_y
    mess = rng.choice([0.5, 2.0, 5.0])
    turn = rng.choice([0.01, 0.03, 0.08])
    decks = rng.choice([-1, 1])
    for row in range(3):
        y = (row - 1) * step_y
        for slot in range(4):
            face = next((face for face in faces if face in _tier_cards(row)), None)
            if face is not None and rng.random() < 0.95:
                faces.remove(face)
                x = (slot - 1.5) * step_x
                layout.flats.append(_laid(rng, face, x, y, mess, turn))
        if rng.random() < 0.9:
            x = decks * (2.5 * step_x + rng.uniform(0, 15))
            untidy = rng.choice([0.7, 3.0])
            for level in range(int(rng.integers(1, 7))):
                height = 2.0 * level
                back = _laid(rng, FIRST_BACK + row, x, y, untidy, 0.02, height)
                layout.flats.append(back)
    nobles = rng.choice(NOBLES, int(rng.integers(0, 6)), replace=False)
    top = 1.5 * step_y + NOBLE_SIZE[1] / 2 + rng.uniform(0, 15)
    upside_down = np.pi if rng.random() < 0.3 else 0.0
    for slot, noble in enumerate(nobles):
        x = (slot - (len(nobles) - 1) / 2) * (NOBLE_SIZE[0] + gap_x)
        tile = _laid(rng, FIRST_NOBLE + int(noble), x, top, mess, turn)
        layout.flats.append(replace(tile, angle=tile.angle + upside_down))

    width, depth = 6.1 * step_x, 3 * step_y + 2 * NOBLE_SIZE[1]
    if rng.random() < 0.75:
        side = rng.choice(["right", "bottom", "left"])
        spacing = rng.uniform(45, 58)
        away = rng.uniform(26, 45)
        for place, color in enumerate(rng.permutation(TOKENS)):
            along = (place - 2.5) * spacing
            match side:
                case "right":
                    x, y = 3 * step_x + 15 + away, along
                case "left":
                    x, y = -3 * step_x - 15 - away, along
                case _:
                    x, y = along, -1.5 * step_y - away
            _add_tokens(rng, layout, int(color), x, y, int(rng.integers(0, 8)))
        if side == "bottom":
            depth += 2 * (away + TOKEN_RADIUS)
        else:
            width += 2 * (away + TOKEN_RADIUS)
    return layout, (width, depth)


def _player_area(rng: Random, faces: list[int]) -> tuple[Layout, tuple[float, float]]:
    """Bought cards in columns, reserved cards, tokens and nobles, in any order."""
    blocks = [
        block
        for block in (
            _columns(rng, faces),
            _reserved(rng, faces),
            _token_group(rng),
            _earned_nobles(rng),
        )
        if block[1][0] > 0
    ]
    layout = Layout()
    if not blocks:
        return layout, (200.0, 100.0)
    gap = rng.uniform(5, 40)
    beside = [blocks[int(i)] for i in rng.permutation(len(blocks))]
    in_front = [beside.pop()] if len(beside) > 1 and rng.random() < 0.4 else []
    depth = max(size[1] for _, size in beside)
    width = sum(size[0] for _, size in beside) + gap * (len(beside) - 1)
    x = -width / 2
    for block, (block_width, block_depth) in beside:
        spare = (depth - block_depth) / 2
        layout.add(block, x + block_width / 2, rng.uniform(-spare, spare), 0.0)
        x += block_width + gap
    for block, size in in_front:
        place = (depth + size[1]) / 2 + rng.uniform(4, 20)
        side = rng.choice([-1, 1])
        layout.add(block, rng.uniform(-0.3, 0.3) * width, side * place, 0.0)
        depth += 2 * size[1]
    return layout, (width, depth)


def _columns(rng: Random, faces: list[int]) -> _Block:
    """Bought cards, mostly with each one covering all but the top of the next."""
    layout = Layout()
    columns = int(rng.integers(0, 6))
    step = CARD_SIZE[0] + rng.uniform(1, 18)
    strip = rng.uniform(17, 34)
    uneven = rng.choice([0.5, 2.0, 4.0])
    turn = rng.choice([0.01, 0.03, 0.08])
    tallest = 0
    for column in range(columns):
        x = (column - (columns - 1) / 2) * step
        count = min(int(rng.choice([1, 2, 3, 4, 5, 6], p=_COLUMN)), len(faces))
        tallest = max(tallest, count)
        for level in range(count):
            height = (count - level) * 3 * _CARD_THICKNESS
            place = _laid(rng, faces.pop(), x, level * strip, uneven, turn, height)
            layout.flats.append(place)
    if not columns:
        return layout, (0.0, 0.0)
    depth = CARD_SIZE[1] + (tallest - 1) * strip
    middle = (tallest - 1) * strip / 2
    layout.flats = [replace(flat, y=flat.y - middle) for flat in layout.flats]
    return layout, (columns * step, depth)


def _reserved(rng: Random, faces: list[int]) -> _Block:
    """Up to three cards, mostly face down, next to each other or overlapping."""
    layout = Layout()
    count = int(rng.integers(0, 4))
    overlap = rng.random() < 0.6
    sideways = rng.random() < 0.7
    side = CARD_SIZE[0] if sideways else CARD_SIZE[1]
    step = rng.uniform(0.25, 0.8) * side if overlap else side + rng.uniform(3, 20)
    angle = rng.normal(0, 0.15)
    for slot in range(count):
        back = rng.random() < 0.8
        face = FIRST_BACK + int(rng.integers(BACKS)) if back else faces.pop()
        along = (slot - (count - 1) / 2) * step
        x, y = (along, 0.0) if sideways else (0.0, along)
        height = (slot + 1) * 3 * _CARD_THICKNESS
        card = _laid(rng, face, x, y, 2.0, 0.06, height)
        layout.flats.append(replace(card, angle=card.angle + angle))
    if not count:
        return layout, (0.0, 0.0)
    length = side + (count - 1) * step
    size = (length, CARD_SIZE[1]) if sideways else (CARD_SIZE[0], length)
    return layout, size


def _token_group(rng: Random) -> _Block:
    """Stacks of tokens close to each other, in a row or in a few rows."""
    layout = Layout()
    colors = rng.permutation(TOKENS)[: int(rng.integers(0, TOKENS + 1))]
    if not len(colors):
        return layout, (0.0, 0.0)
    in_row = int(rng.integers(1, len(colors) + 1))
    rows = -(-len(colors) // in_row)
    step = 2 * TOKEN_RADIUS + rng.uniform(1, 18)
    for place, color in enumerate(colors):
        x = (place % in_row - (in_row - 1) / 2) * step + rng.normal(0, 2)
        y = (place // in_row - (rows - 1) / 2) * step + rng.normal(0, 2)
        _add_tokens(rng, layout, int(color), x, y, int(rng.integers(1, 6)))
    return layout, (in_row * step, rows * step)


def _earned_nobles(rng: Random) -> _Block:
    layout = Layout()
    nobles = rng.permutation(NOBLES)[: int(rng.choice([0, 1, 2], p=[0.5, 0.35, 0.15]))]
    step = NOBLE_SIZE[0] + rng.uniform(2, 15)
    for slot, noble in enumerate(nobles):
        x = (slot - (len(nobles) - 1) / 2) * step
        layout.flats.append(_laid(rng, FIRST_NOBLE + int(noble), x, 0.0, 3, 0.1))
    return layout, (len(nobles) * step, NOBLE_SIZE[1])


def _scattered(rng: Random) -> tuple[Layout, float]:
    """Anything anywhere, down to a single stack on an empty table."""
    layout = Layout()
    width = float(np.exp(rng.uniform(np.log(130), np.log(600))))
    crowd = width / 600
    cards = 0 if rng.random() < 0.3 else int(rng.integers(1, 3 + round(9 * crowd)))
    for height in range(cards):
        x, y = rng.uniform(-width / 2, width / 2, 2)
        face = int(rng.integers(FIRST_NOBLE + NOBLES))
        angle = rng.uniform(-np.pi, np.pi)
        layout.flats.append(Flat(face, x, y, angle, height * _CARD_THICKNESS))
    for _ in range(int(rng.integers(1, 2 + round(8 * crowd)))):
        x, y = rng.uniform(-width / 2, width / 2, 2)
        color, count = int(rng.integers(TOKENS)), int(rng.integers(1, 8))
        _add_tokens(rng, layout, color, x, y, count)
    return layout, width


def _laid(
    rng: Random,
    face: int,
    x: float,
    y: float,
    mess: float,
    turn: float,
    height: float = 0.0,
) -> Flat:
    dx, dy = rng.normal(0, mess, 2)
    return Flat(face, x + dx, y + dy, rng.normal(0, turn), height)


def _tier_cards(row: int) -> range:
    return [range(0, 40), range(40, 70), range(70, 90)][row]


def _add_tokens(
    rng: Random, layout: Layout, color: int, x: float, y: float, count: int
) -> None:
    """One stack, several smaller ones, or tokens spread on the table."""
    way = rng.choice(["stack", "split", "spread"], p=[0.6, 0.25, 0.15])
    sizes: list[int] = []
    while count > 0:
        limit = {"stack": TALLEST_STACK, "split": max(1, count - 1), "spread": 1}[way]
        size = min(count, limit if way != "split" else int(rng.integers(1, limit + 1)))
        sizes.append(size)
        count -= size
    angle = rng.uniform(0, 2 * np.pi)
    gap = 2 * TOKEN_RADIUS * rng.uniform(1.0, 1.15)
    if way == "spread":
        gap *= rng.uniform(0.6, 1.1)
    for place, size in enumerate(sizes):
        along = (place - (len(sizes) - 1) / 2) * gap
        dx, dy = along * np.cos(angle), along * np.sin(angle)
        spot = np.array([x + dx, y + dy])
        taken = [np.linalg.norm(s.centers[0, :2] - spot) for s in layout.stacks]
        if min(taken, default=np.inf) < gap * 0.9:
            continue
        layout.stacks.append(random_stack(rng, color, spot[0], spot[1], size))


def _background(
    rng: Random, parts: Components, camera: Camera, size: tuple[int, int]
) -> Image:
    side = min(512, max(size))
    if parts.surfaces and rng.random() < 0.5:
        picture = parts.surfaces[int(rng.integers(len(parts.surfaces)))]
        surface = random_part(rng, picture, (side, side))
    else:
        surface = table_surface(rng, side)
    reach = float(np.linalg.norm(camera.position)) * rng.uniform(0.3, 1.5)
    signs = np.array([[-1, 1, 0], [1, 1, 0], [1, -1, 0], [-1, -1, 0]])
    corners = camera.project(signs * 100.0)
    source = np.array([[-1, 1], [1, 1], [1, -1], [-1, -1]], np.float32)
    source = (source * np.array([1, -1], np.float32) * 100 / reach + 1) * side / 2
    transform = cv2.getPerspectiveTransform(source.astype(np.float32), corners)
    table = cv2.warpPerspective(
        surface, transform, size, borderMode=cv2.BORDER_REFLECT
    ).astype(np.uint8)
    if parts.surroundings and rng.random() < 0.35:
        _show_surroundings(rng, parts, table)
    return table


def _show_surroundings(rng: Random, parts: Components, table: Image) -> None:
    """Replaces the top of the picture with what is behind a round table."""
    height, width = table.shape[:2]
    picture = parts.surroundings[int(rng.integers(len(parts.surroundings)))]
    rise = int(height * rng.uniform(0.08, 0.4))
    room = random_part(rng, picture, (width, rise))
    behind = np.full((rise, width), 255, np.uint8)
    center = (int(width * rng.uniform(0.2, 0.8)), int(rise * rng.uniform(0.3, 0.9)))
    radii = (int(width * rng.uniform(0.6, 1.5)), 2 * rise)
    cv2.ellipse(behind, (center[0], center[1] + radii[1]), radii, 0, 0, 360, 0, -1)
    table[:rise][behind > 0] = room[behind > 0]


def _scatter_clutter(rng: Random, painter: Painter) -> None:
    """Coasters, papers and other things that do not belong to the game."""
    if rng.random() < 0.6:
        return
    camera = painter.camera
    reach = 0.6 * float(np.linalg.norm(camera.position))
    for _ in range(int(rng.integers(1, 6))):
        picture = table_surface(rng, 96)
        alpha = np.full((96, 96), 255, np.uint8)
        if rng.random() < 0.5:
            alpha = np.zeros((96, 96), np.uint8)
            cv2.circle(alpha, (48, 48), 47, 255, -1, cv2.LINE_AA)
            if rng.random() < 0.5:
                inner = int(rng.integers(20, 44))
                cv2.circle(
                    picture, (48, 48), inner, rng.uniform(0, 255, 3).tolist(), -1
                )
        width, height = rng.uniform(25, 220, 2)
        if rng.random() < 0.5:
            height = width
        x, y = rng.uniform(-reach, reach, 2)
        place = Flat(0, x, y, rng.uniform(0, np.pi))
        corners = camera.project(_outline(place, width, height, 0.0))
        paste(painter, picture, alpha, corners, 0)


def _draw_flat(painter: Painter, parts: Components, flat: Flat, item: int) -> Points:
    width, height = NOBLE_SIZE if flat.face >= FIRST_NOBLE else CARD_SIZE
    outline = _outline(flat, width, height, flat.height + _CARD_THICKNESS)
    corners = painter.camera.project(outline)
    picture = parts.faces[flat.face]
    alpha = _rounded(picture.shape[1], picture.shape[0], width)
    paste(painter, picture, alpha, corners, item)
    return corners


def _outline(place: Flat, width: float, height: float, level: float) -> Vectors:
    """Corners of something flat on the table, from its own top left."""
    signs = np.array([[-1, 1], [1, 1], [1, -1], [-1, -1]]) / 2
    cos, sin = np.cos(place.angle), np.sin(place.angle)
    turn = np.array([[cos, -sin], [sin, cos]])
    corners = signs * np.array([width, height]) @ turn.T + [place.x, place.y]
    return np.hstack([corners, np.full((4, 1), level)])


def paste(
    painter: Painter, picture: Image, alpha: Image, corners: Points, item: int
) -> None:
    """Draws a flat picture with its corners at the given places."""
    left, top = np.floor(corners.min(axis=0)).astype(int) - 1
    right, bottom = np.ceil(corners.max(axis=0)).astype(int) + 2
    if right - left > 4000 or bottom - top > 4000:
        return
    side = float(np.linalg.norm(corners[1] - corners[0]))
    rise = float(np.linalg.norm(corners[3] - corners[0]))
    shrink = min(max(side / picture.shape[1], rise / picture.shape[0], 0.02) * 1.3, 1.0)
    if shrink < 1:
        size = (
            max(2, round(picture.shape[1] * shrink)),
            max(2, round(picture.shape[0] * shrink)),
        )
        picture = cv2.resize(picture, size, interpolation=cv2.INTER_AREA).astype(
            np.uint8
        )
        alpha = cv2.resize(alpha, size, interpolation=cv2.INTER_AREA).astype(np.uint8)
    height, width = picture.shape[:2]
    source = np.array([[0, 0], [width, 0], [width, height], [0, height]], np.float32)
    target = (corners - np.array([left, top])).astype(np.float32)
    transform = cv2.getPerspectiveTransform(source, target)
    size = (int(right - left), int(bottom - top))
    part = cv2.warpPerspective(
        picture, transform, size, borderMode=cv2.BORDER_REPLICATE
    ).astype(np.uint8)
    shape = cv2.warpPerspective(alpha, transform, size).astype(np.uint8)
    painter.cover(int(left), int(top), part, shape, item)


def _rounded(width: int, height: int, real_width: float) -> Image:
    radius = round(_CORNER_RADIUS * width / real_width)
    alpha = np.zeros((height, width), np.uint8)
    cv2.rectangle(alpha, (radius, 0), (width - radius, height), 255, -1)
    cv2.rectangle(alpha, (0, radius), (width, height - radius), 255, -1)
    for x in (radius, width - radius - 1):
        for y in (radius, height - radius - 1):
            cv2.circle(alpha, (x, y), radius, 255, -1, cv2.LINE_AA)
    return alpha


def _ring(center: Vectors, lift: float) -> Vectors:
    angles = np.arange(_SEGMENTS) * 2 * np.pi / _SEGMENTS
    circle = np.stack([np.cos(angles), np.sin(angles)], axis=1) * TOKEN_RADIUS
    heights = np.full((_SEGMENTS, 1), center[2] + lift)
    return np.hstack([center[:2] + circle, heights])


def _cast_shadows(rng: Random, painter: Painter, stacks: list[Stack]) -> None:
    if not stacks:
        return
    shade = np.zeros(painter.owners.shape, np.uint8)
    slant = rng.normal(0, 0.8, 2)
    for stack in stacks:
        top = stack.centers[-1].copy()
        rise = top[2] + stack.thickness
        ground = np.append(stack.centers[0, :2], 0.0)
        far = np.append(top[:2] + slant * rise, 0.0)
        outline = np.vstack([_ring(ground, 0.0), _ring(far, 0.0)])
        hull = cv2.convexHull(painter.camera.project(outline))
        cv2.fillPoly(shade, [np.round(hull).astype(np.int32)], 255)
    _darken(painter, shade, rng.uniform(1.0, 6.0), rng.uniform(0.15, 0.6))
    _cast_contact_shadows(rng, painter, stacks)


def _cast_contact_shadows(rng: Random, painter: Painter, stacks: list[Stack]) -> None:
    """A narrow dark edge on the table, easily mistaken for one more token."""
    shade = np.zeros(painter.owners.shape, np.uint8)
    wider = rng.uniform(1.0, 1.06)
    for stack in stacks:
        center = np.append(stack.centers[0, :2], 0.0)
        ring = (_ring(center, 0.0) - center) * wider + center
        outline = np.round(painter.camera.project(ring)).astype(np.int32)
        cv2.fillPoly(shade, [outline], 255)
    _darken(painter, shade, rng.uniform(0.6, 2.5), rng.uniform(0.0, 0.8))


def _darken(painter: Painter, shade: Image, softness: float, strength: float) -> None:
    soft = cv2.GaussianBlur(shade, (0, 0), softness).astype(np.float32)
    painter.canvas[:] = (
        painter.canvas * (1 - soft[..., None] / 255 * strength)
    ).astype(np.uint8)


def _draw_stack(
    rng: Random, painter: Painter, parts: Components, stack: Stack, item: int
) -> Points:
    camera = painter.camera
    rings = [
        (camera.project(_ring(c, 0.0)), camera.project(_ring(c, stack.thickness)))
        for c in stack.centers
    ]
    outline = np.vstack([points for pair in rings for points in pair])
    low = np.floor(outline.min(axis=0)).astype(int) - 2
    high = np.ceil(outline.max(axis=0)).astype(int) + 3
    width, height = high - low
    box = np.array(
        [low, [high[0], low[1]], high, [low[0], high[1]]], np.float32
    ) + np.array([[2, 2], [-3, 2], [-3, -3], [2, -3]], np.float32)
    if width > 2000 or height > 2000:
        return box

    face = parts.tokens[stack.color]
    edge = _edge_color(face)
    bands = _side_bands(rng)
    light, contrast = rng.uniform(0, 2 * np.pi), rng.uniform(0.05, 0.3)
    part = np.zeros((height * _SHARP, width * _SHARP, 3), np.uint8)
    alpha = np.zeros((height * _SHARP, width * _SHARP), np.uint8)

    def place(points: Points) -> np.ndarray[tuple[int, ...], np.dtype[np.int32]]:
        return np.round((points - low) * _SHARP).astype(np.int32)

    middle = (np.arange(_SEGMENTS) + 0.5) * 2 * np.pi / _SEGMENTS
    outward = np.stack([np.cos(middle), np.sin(middle)], axis=1)
    shifts = np.linalg.norm(np.diff(stack.centers[:, :2], axis=0), axis=1)
    open_tops = [*(shifts > _HIDDEN_SHIFT), True]
    for center, (bottom, top), is_open in zip(
        stack.centers, rings, open_tops, strict=True
    ):
        edges = center[:2] + outward * TOKEN_RADIUS
        facing = ((camera.position[:2] - edges) * outward).sum(axis=1) > 0
        base, upper = place(bottom), place(top)
        levels = [
            place((bottom + (top - bottom) * share).astype(np.float32))
            for share in np.linspace(0, 1, len(bands) + 1)
        ]
        for i in np.flatnonzero(facing):
            j = (i + 1) % _SEGMENTS
            shade = 1 - contrast + contrast * np.cos(middle[i] - light)
            side = np.array([base[i], base[j], upper[j], upper[i]])
            cv2.fillConvexPoly(alpha, side, 255)
            for band, below, above in zip(bands, levels, levels[1:], strict=False):
                strip = np.array([below[i], below[j], above[j], above[i]])
                color = np.minimum(edge * shade * band, 255)
                cv2.fillConvexPoly(part, strip, color.tolist())
        cv2.fillConvexPoly(part, upper, (edge * 0.95).tolist())
        cv2.fillConvexPoly(alpha, upper, 255)
        if is_open:
            corners = camera.project(_face_square(rng, center, stack.thickness))
            _draw_token_face(part, face, ((corners - low) * _SHARP).astype(np.float32))

    size = (int(width), int(height))
    part = cv2.resize(part, size, interpolation=cv2.INTER_AREA).astype(np.uint8)
    alpha = cv2.resize(alpha, size, interpolation=cv2.INTER_AREA).astype(np.uint8)
    painter.cover(int(low[0]), int(low[1]), part, alpha, item)
    return box


def _side_bands(rng: Random) -> Vectors:
    """Brightness of the side of a token from the bottom to the top.

    The gap between two tokens is a dark line, a faint one, or not visible at all.
    """
    gap = rng.uniform(0, 0.55)
    bands = np.array([1 - gap, 1 - gap * rng.uniform(0, 0.5), 1, 1, 1])
    bands[-1] += rng.uniform(-0.15, 0.25)
    return bands * rng.uniform(0.6, 1.05)


def _face_square(rng: Random, center: Vectors, thickness: float) -> Vectors:
    """Corners of the picture on top of a token, turned at random."""
    angle = rng.uniform(0, 2 * np.pi) + np.array([3, 1, -1, -3]) * np.pi / 4
    # The width of the rim differs a little between tokens.
    reach = TOKEN_RADIUS * rng.uniform(0.975, 1.0) * np.sqrt(2)
    square = center[:2] + np.stack([np.cos(angle), np.sin(angle)], axis=1) * reach
    return np.hstack([square, np.full((4, 1), center[2] + thickness)])


def _draw_token_face(part: Image, face: Image, corners: Points) -> None:
    left, top = np.maximum(np.floor(corners.min(axis=0)).astype(int), 0)
    limit = [part.shape[1], part.shape[0]]
    right, bottom = np.minimum(np.ceil(corners.max(axis=0)).astype(int) + 1, limit)
    corners = (corners - np.array([left, top])).astype(np.float32)
    side = face.shape[0]
    length = float(np.linalg.norm(corners[1] - corners[0]))
    if length < side / 1.5:
        side = max(4, round(length * 1.3))
        face = cv2.resize(face, (side, side), interpolation=cv2.INTER_AREA).astype(
            np.uint8
        )
    disc = np.zeros((side, side), np.uint8)
    cv2.circle(disc, (side // 2, side // 2), side // 2 - 1, 255, -1, cv2.LINE_AA)
    source = np.array([[0, 0], [side, 0], [side, side], [0, side]], np.float32)
    transform = cv2.getPerspectiveTransform(source, corners)
    size = (int(right - left), int(bottom - top))
    drawn = cv2.warpPerspective(face, transform, size)
    weight = cv2.warpPerspective(disc, transform, size)[..., None] / np.float32(255)
    place = part[top:bottom, left:right]
    place[:] = (place * (1 - weight) + drawn * weight).astype(np.uint8)


def _edge_color(face: Image) -> np.ndarray[tuple[int], np.dtype[np.float64]]:
    side = face.shape[0]
    ring = np.zeros((side, side), np.uint8)
    cv2.circle(ring, (side // 2, side // 2), round(side * 0.46), 255, round(side / 25))
    return np.median(face[ring > 0].astype(np.float64), axis=0)


def _is_inside(corners: Points, size: tuple[int, int]) -> bool:
    """Whether a shape fits in the photo, apart from a few pixels."""
    slack = 4
    low, high = corners.min(axis=0), corners.max(axis=0)
    return bool((low > -slack).all() and (high < np.array(size) + slack).all())
