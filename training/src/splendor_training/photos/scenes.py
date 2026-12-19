"""Composes photos of invented tables from pictures of the parts of the game."""

from dataclasses import dataclass, field

import cv2
import numpy as np
from splendor_photos.components import (
    BACKS,
    CARD,
    CARDS,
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
from splendor_training.photos.effects import Random, photograph, table_surface

_CARD_THICKNESS = 0.4
_LEAST_VISIBLE = 0.45
_CORNER_RADIUS = 3.0
_SEGMENTS = 40
_SHARP = 2
"""Stacks are drawn this many times larger and then reduced, for smooth edges."""


@dataclass(frozen=True)
class Item:
    """Something to find in a photo."""

    kind: int
    corners: Points
    """Of the card itself, or of the box around a stack, from the top left."""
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
    """A photo of a shared table, of one player's things, or of scattered parts."""
    kind = rng.choice(["table", "player", "scattered"], p=[0.5, 0.3, 0.2])
    match kind:
        case "table":
            layout, extent = _shared_table(rng)
        case "player":
            layout, extent = _player_area(rng)
        case _:
            layout, extent = _scattered(rng)
    camera = random_camera(rng, extent, size)
    return render(rng, parts, layout, camera, size)


def random_camera(rng: Random, extent: float, size: tuple[int, int]) -> Camera:
    """Frames an area of the given width in millimetres."""
    steep = rng.random() < 0.25
    elevation = np.radians(rng.uniform(70, 90) if steep else rng.uniform(28, 72))
    from_side = rng.random() < 0.15
    azimuth = rng.uniform(-np.pi, np.pi) if from_side else rng.normal(0, 0.25)
    longest = max(size)
    focal = longest * rng.uniform(0.75, 1.6)
    distance = extent * focal / longest * rng.uniform(0.8, 1.3)
    target = np.append(rng.normal(0, extent * 0.05, 2), 0.0)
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
    canvas = _background(rng, camera, size)
    painter = Painter(camera, canvas, np.zeros((height, width), np.int16))
    items: list[Item] = []

    for flat in sorted(layout.flats, key=lambda flat: flat.height):
        corners = _draw_flat(painter, parts, flat, len(items) + 1)
        kind = NOBLE if flat.face >= FIRST_NOBLE else CARD
        items.append(Item(kind, corners, face=flat.face))

    _cast_shadows(rng, painter, layout.stacks)
    towards = [
        float(np.linalg.norm(camera.position - stack.centers[0]))
        for stack in layout.stacks
    ]
    for i in np.argsort(towards)[::-1]:
        stack = layout.stacks[i]
        corners = _draw_stack(rng, painter, parts, stack, len(items) + 1)
        items.append(Item(FIRST_TOKEN + stack.color, corners, count=len(stack.centers)))

    found = [
        item
        for number, item in enumerate(items, 1)
        if painter.visible(number) >= _LEAST_VISIBLE and _is_inside(item, size)
    ]
    return photograph(painter.canvas, rng), found


def random_stack(rng: Random, color: int, x: float, y: float, count: int) -> Stack:
    """A neat, crooked or leaning stack."""
    thickness = TOKEN_THICKNESS * rng.uniform(0.98, 1.02)
    crooked = rng.normal(0, rng.choice([0.4, 1.2, 2.5]), (count, 2))
    lean = np.arange(count)[:, None] * rng.normal(0, rng.choice([0.0, 0.5, 1.5]), 2)
    places = np.array([x, y]) + crooked + lean
    heights = np.arange(count)[:, None] * thickness
    centers = np.hstack([places, heights]).astype(np.float64)
    return Stack(color, centers, thickness)


def _shared_table(rng: Random) -> tuple[Layout, float]:
    """Three rows of cards with decks, nobles above and the bank at any side."""
    layout = Layout()
    gap_x, gap_y = rng.uniform(2, 22), rng.uniform(2, 22)
    step_x, step_y = CARD_SIZE[0] + gap_x, CARD_SIZE[1] + gap_y
    mess = rng.choice([0.5, 2.0, 5.0])
    turn = rng.choice([0.01, 0.03, 0.08])
    for row in range(3):
        faces = rng.choice(_tier_cards(row), 4, replace=False)
        y = (row - 1) * step_y
        for slot, face in enumerate(faces):
            if rng.random() < 0.93:
                x = (slot - 1.5) * step_x
                layout.flats.append(_laid(rng, int(face), x, y, mess, turn))
        if rng.random() < 0.85:
            x = -2.5 * step_x - rng.uniform(0, 15)
            for level in range(int(rng.integers(1, 5))):
                back = _laid(rng, FIRST_BACK + row, x, y, 0.7, 0.01, 2.0 * level)
                layout.flats.append(back)
    nobles = rng.choice(NOBLES, int(rng.integers(0, 6)), replace=False)
    top = 1.5 * step_y + NOBLE_SIZE[1] / 2 + rng.uniform(0, 15)
    for slot, noble in enumerate(nobles):
        x = (slot - (len(nobles) - 1) / 2) * (NOBLE_SIZE[0] + gap_x)
        layout.flats.append(_laid(rng, FIRST_NOBLE + int(noble), x, top, mess, turn))

    side = rng.choice(["right", "bottom", "left"])
    for place, color in enumerate(rng.permutation(TOKENS)):
        along = (place - 2.5) * rng.uniform(46, 56)
        away = rng.uniform(26, 45)
        match side:
            case "right":
                x, y = 2 * step_x + away, along
            case "left":
                x, y = -3.1 * step_x - away, along
            case _:
                x, y = along, -1.5 * step_y - away
        _add_tokens(rng, layout, int(color), x, y, int(rng.integers(0, 8)))
    return layout, 6.2 * step_x


def _player_area(rng: Random) -> tuple[Layout, float]:
    """Bought cards in piles by color, with tokens and nobles around them."""
    layout = Layout()
    faces = list(rng.permutation(CARDS))
    piles = int(rng.integers(0, 6))
    step = CARD_SIZE[0] + rng.uniform(1, 15)
    strip = rng.uniform(16, 30)
    for pile in range(piles):
        x = (pile - (piles - 1) / 2) * step
        for level in range(int(rng.integers(1, 5))):
            y = 40 - level * strip
            height = level * 3 * _CARD_THICKNESS
            layout.flats.append(_laid(rng, int(faces.pop()), x, y, 1.5, 0.02, height))
    for slot in range(int(rng.integers(0, 3))):
        x = (slot - 1) * (NOBLE_SIZE[0] + 8)
        noble = FIRST_NOBLE + (slot * 3 + int(rng.integers(3))) % NOBLES
        layout.flats.append(_laid(rng, noble, x, 130, 3, 0.05))
    for slot in range(int(rng.integers(0, 4))):
        hidden = rng.random() < 0.5
        face = FIRST_BACK + int(rng.integers(BACKS)) if hidden else int(faces.pop())
        x = -(piles / 2 + 0.8) * step
        layout.flats.append(_laid(rng, face, x, 60 - slot * 92, 3, 0.1))
    for place, color in enumerate(rng.permutation(TOKENS)):
        x = (place - 2.5) * rng.uniform(44, 60)
        y = rng.uniform(-150, -100)
        if rng.random() < 0.7:
            _add_tokens(rng, layout, int(color), x, y, int(rng.integers(1, 6)))
    return layout, max(330.0, (piles + 2) * step)


def _scattered(rng: Random) -> tuple[Layout, float]:
    layout = Layout()
    width = rng.uniform(250, 600)
    for height in range(int(rng.integers(1, 12))):
        x, y = rng.uniform(-width / 2, width / 2, 2)
        face = int(rng.integers(FIRST_NOBLE + NOBLES))
        angle = rng.uniform(-np.pi, np.pi)
        layout.flats.append(Flat(face, x, y, angle, height * _CARD_THICKNESS))
    for _ in range(int(rng.integers(1, 10))):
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


def _background(rng: Random, camera: Camera, size: tuple[int, int]) -> Image:
    side = min(512, max(size))
    surface = table_surface(rng, side)
    reach = float(np.linalg.norm(camera.position)) * 1.5
    signs = np.array([[-1, 1, 0], [1, 1, 0], [1, -1, 0], [-1, -1, 0]])
    corners = camera.project(signs * 100.0)
    source = np.array([[-1, 1], [1, 1], [1, -1], [-1, -1]], np.float32)
    source = (source * np.array([1, -1], np.float32) * 100 / reach + 1) * side / 2
    transform = cv2.getPerspectiveTransform(source.astype(np.float32), corners)
    return cv2.warpPerspective(
        surface, transform, size, borderMode=cv2.BORDER_REFLECT
    ).astype(np.uint8)


def _draw_flat(painter: Painter, parts: Components, flat: Flat, item: int) -> Points:
    width, height = NOBLE_SIZE if flat.face >= FIRST_NOBLE else CARD_SIZE
    signs = np.array([[-1, 1], [1, 1], [1, -1], [-1, -1]]) / 2
    turn = np.array(
        [
            [np.cos(flat.angle), -np.sin(flat.angle)],
            [np.sin(flat.angle), np.cos(flat.angle)],
        ]
    )
    places = signs * np.array([width, height]) @ turn.T + [flat.x, flat.y]
    corners = painter.camera.project(
        np.hstack([places, np.full((4, 1), flat.height + _CARD_THICKNESS)])
    )
    picture = parts.faces[flat.face]
    alpha = _rounded(picture.shape[1], picture.shape[0], width)
    paste(painter, picture, alpha, corners, item)
    return corners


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
    soft = cv2.GaussianBlur(shade, (0, 0), rng.uniform(1.0, 6.0)).astype(np.float32)
    painter.canvas[:] = (
        painter.canvas * (1 - soft[..., None] / 255 * rng.uniform(0.15, 0.6))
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
    stripe = np.clip(edge + rng.uniform(-40, 160), 0, 255)
    stripes = int(rng.choice([0, 4, 6, 8]))
    light = rng.uniform(0, 2 * np.pi)
    part = np.zeros((height * _SHARP, width * _SHARP, 3), np.uint8)
    alpha = np.zeros((height * _SHARP, width * _SHARP), np.uint8)

    def place(points: Points) -> np.ndarray[tuple[int, ...], np.dtype[np.int32]]:
        return np.round((points - low) * _SHARP).astype(np.int32)

    middle = (np.arange(_SEGMENTS) + 0.5) * 2 * np.pi / _SEGMENTS
    outward = np.stack([np.cos(middle), np.sin(middle)], axis=1)
    for center, (bottom, top) in zip(stack.centers, rings, strict=True):
        edges = center[:2] + outward * TOKEN_RADIUS
        facing = ((camera.position[:2] - edges) * outward).sum(axis=1) > 0
        turn = rng.uniform(0, 2 * np.pi)
        base, upper = place(bottom), place(top)
        groove = place((bottom * 0.82 + top * 0.18).astype(np.float32))
        for i in np.flatnonzero(facing):
            j = (i + 1) % _SEGMENTS
            marked = stripes and np.sin((middle[i] + turn) * stripes) > 0.3
            shade = 0.72 + 0.28 * np.cos(middle[i] - light)
            color = (stripe if marked else edge) * shade
            side = np.array([base[i], base[j], upper[j], upper[i]])
            cv2.fillConvexPoly(part, side, color.tolist())
            cv2.fillConvexPoly(alpha, side, 255)
            line = np.array([base[i], base[j], groove[j], groove[i]])
            cv2.fillConvexPoly(part, line, (color * 0.55).tolist())
        cv2.fillConvexPoly(part, upper, (edge * 0.95).tolist())
        cv2.fillConvexPoly(alpha, upper, 255)

    size = (int(width), int(height))
    part = cv2.resize(part, size, interpolation=cv2.INTER_AREA).astype(np.uint8)
    alpha = cv2.resize(alpha, size, interpolation=cv2.INTER_AREA).astype(np.uint8)
    painter.cover(int(low[0]), int(low[1]), part, alpha, item)

    area = painter.drawn[item]
    _draw_token_face(rng, painter, face, stack, item)
    painter.drawn[item] = area
    return box


def _draw_token_face(
    rng: Random, painter: Painter, face: Image, stack: Stack, item: int
) -> None:
    top = stack.centers[-1]
    angle = rng.uniform(0, 2 * np.pi) + np.array([3, 1, -1, -3]) * np.pi / 4
    reach = TOKEN_RADIUS * np.sqrt(2)
    square = top[:2] + np.stack([np.cos(angle), np.sin(angle)], axis=1) * reach
    heights = np.full((4, 1), top[2] + stack.thickness)
    corners = painter.camera.project(np.hstack([square, heights]))
    side = face.shape[0]
    alpha = np.zeros((side, side), np.uint8)
    cv2.circle(alpha, (side // 2, side // 2), side // 2 - 1, 255, -1, cv2.LINE_AA)
    paste(painter, face, alpha, corners, item)


def _edge_color(face: Image) -> np.ndarray[tuple[int], np.dtype[np.float64]]:
    side = face.shape[0]
    ring = np.zeros((side, side), np.uint8)
    cv2.circle(ring, (side // 2, side // 2), round(side * 0.46), 255, round(side / 25))
    return np.median(face[ring > 0].astype(np.float64), axis=0)


def _is_inside(item: Item, size: tuple[int, int]) -> bool:
    """Whether the whole item fits in the photo, apart from a few pixels."""
    slack = 4
    low, high = item.corners.min(axis=0), item.corners.max(axis=0)
    return bool((low > -slack).all() and (high < np.array(size) + slack).all())
