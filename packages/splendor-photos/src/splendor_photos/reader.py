"""Finds cards, nobles and stacks of tokens in a photo."""

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Protocol, cast

import cv2
import numpy as np
import onnxruntime  # pyright: ignore[reportMissingTypeStubs]
from numpy.typing import NDArray

from splendor_photos.components import (
    CARD,
    FIRST_BACK,
    FIRST_NOBLE,
    FIRST_TOKEN,
    NOBLE,
)
from splendor_photos.images import (
    Image,
    Points,
    cut_stack,
    fit,
    normalize,
    straighten,
)

NETWORKS = ("detector", "reader", "counter")
_LONGEST_SIDE = 1024
_LEAST_CHANCE = 0.3
_SURE_CHANCE = 0.5
"""A center this likely no longer lowers the certainty of what was recognised."""
_CELL = 4
_REPEATED = 0.5
_SAME = 0.5
"""Two boxes around tokens of one color that overlap more show the same stack."""
_MARGIN = 0.15
_LEAST_AREA = 5
"""Times the size of the largest part, as the detector misses what fills a picture."""
_WORTH_A_CLOSER_LOOK = 0.8
"""Parts of the game that fill less of the photo are searched for once more."""

type Values = NDArray[np.float32]


@dataclass(frozen=True)
class Found:
    """A card, a noble or a stack of tokens seen in a photo."""

    kind: int
    corners: Points
    """In pixels of the photo. Cards start from their own top left corner."""
    certainty: float
    face: int = -1
    """What a card or noble is, see `splendor_photos.components`."""
    count: int = 1
    """Tokens in the stack."""

    @property
    def is_token(self) -> bool:
        return self.kind >= FIRST_TOKEN

    @property
    def is_back(self) -> bool:
        return FIRST_BACK <= self.face < FIRST_NOBLE

    @property
    def center(self) -> Values:
        return self.corners.mean(axis=0)


class _Session(Protocol):
    def run(
        self, outputs: list[str] | None, inputs: dict[str, Values]
    ) -> list[Values]: ...


class PhotoReader:
    def __init__(self, folder: Path) -> None:
        """Raises `FileNotFoundError` if a network is missing in the folder."""
        self._detector, self._reader, self._counter = (
            _open(folder / f"{name}.onnx") for name in NETWORKS
        )

    def read(self, photo: Image) -> list[Found]:
        spots = self._find(photo)
        area = _area(spots, photo)
        if area is not None:
            left, top, right, bottom = area
            low, high = np.array([left, top], np.float32), np.array([right, bottom])
            outside = [
                spot
                for spot in spots
                if (spot.center < low).any() or (spot.center > high).any()
            ]
            closer = self._find(photo[top:bottom, left:right])
            spots = outside + [replace(s, corners=s.corners + low) for s in closer]
        flats = [spot for spot in spots if not spot.is_token]
        stacks = [spot for spot in spots if spot.is_token]
        return _doubt_repeated(self._name(photo, flats)) + self._count(photo, stacks)

    def _find(self, photo: Image) -> list[Found]:
        small, scale = fit(photo, _LONGEST_SIDE)
        centers, corners = self._detector.run(None, {"images": normalize(small[None])})
        return _locate(centers[0], corners[0], scale)

    def _name(self, photo: Image, spots: list[Found]) -> list[Found]:
        if not spots:
            return []
        cuts = np.stack([straighten(photo, spot.corners) for spot in spots])
        chances = self._reader.run(None, {"images": normalize(cuts)})[0]
        best = chances.argmax(axis=1)
        return [
            replace(
                spot,
                # Seen from an angle a noble may look like a card until it is read.
                kind=NOBLE if i >= FIRST_NOBLE else CARD,
                face=int(i),
                certainty=spot.certainty * float(row[i]),
            )
            for spot, row, i in zip(spots, chances, best, strict=True)
        ]

    def _count(self, photo: Image, spots: list[Found]) -> list[Found]:
        if not spots:
            return []
        cuts = np.stack([cut_stack(photo, spot.corners) for spot in spots])
        chances = self._counter.run(None, {"images": normalize(cuts)})[0]
        best = chances.argmax(axis=1)
        return [
            replace(spot, count=int(i) + 1, certainty=spot.certainty * float(row[i]))
            for spot, row, i in zip(spots, chances, best, strict=True)
        ]


def decode(data: bytes) -> Image:
    """Opens a JPEG, PNG or WebP. Raises `ValueError` for anything else."""
    if data:
        photo = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if photo is not None:
            return photo.astype(np.uint8)
    raise ValueError("photo_format")


def _open(path: Path) -> _Session:
    if not path.is_file():
        raise FileNotFoundError(path)
    session = onnxruntime.InferenceSession(  # pyright: ignore[reportUnknownMemberType]
        path, providers=["CPUExecutionProvider"]
    )
    return cast(_Session, session)


def _locate(centers: Values, corners: Values, scale: float) -> list[Found]:
    """Turns maps of centers and corners into places in the original photo."""
    spots: list[Found] = []
    neighbourhood = np.ones((3, 3), np.uint8)
    for kind, chances in enumerate(centers):
        peaks = chances == cv2.dilate(chances, neighbourhood)
        for row, column in np.argwhere(peaks & (chances > _LEAST_CHANCE)):
            cell = (np.array([column, row], np.float32) + 0.5) * _CELL
            places = corners[:, row, column].reshape(4, 2) + cell
            certainty = min(1.0, float(chances[row, column]) / _SURE_CHANCE)
            places = (places / scale).astype(np.float32)
            spots.append(Found(kind, places, certainty))
    spots.sort(key=lambda spot: spot.certainty, reverse=True)
    kept: list[Found] = []
    for spot in spots:
        if not any(_is_same_place(spot, other) for other in kept):
            kept.append(spot)
    return kept


def _area(spots: list[Found], photo: Image) -> tuple[int, int, int, int] | None:
    """The part of the photo with the game, if looking closer at it makes sense."""
    sure = [spot.corners for spot in spots if spot.certainty == 1]
    if not sure:
        return None
    points = np.vstack(sure)
    size = np.array([photo.shape[1], photo.shape[0]])
    low, high = points.min(axis=0), points.max(axis=0)
    largest = max(float(np.ptp(corners, axis=0).max()) for corners in sure)
    extent = float((high - low).max())
    margin = max(_MARGIN * extent, (_LEAST_AREA * largest - extent) / 2)
    low = np.maximum(low - margin, 0).astype(int)
    high = np.minimum(high + margin, size).astype(int)
    if (high - low).max() > _WORTH_A_CLOSER_LOOK * size.max():
        return None
    return int(low[0]), int(low[1]), int(high[0]), int(high[1])


def _is_same_place(one: Found, other: Found) -> bool:
    if one.is_token != other.is_token:
        return False
    if one.is_token and one.kind == other.kind and _overlap(one, other) > _SAME:
        return True
    sides = other.corners.max(axis=0) - other.corners.min(axis=0)
    distance = float(np.linalg.norm(one.center - other.center))
    return distance < 0.25 * float(sides.min())


def _overlap(one: Found, other: Found) -> float:
    """The part of the area of both boxes that they share."""
    lows = np.stack([spot.corners.min(axis=0) for spot in (one, other)])
    highs = np.stack([spot.corners.max(axis=0) for spot in (one, other)])
    shared = float(np.maximum(highs.min(axis=0) - lows.max(axis=0), 0).prod())
    return shared / (float((highs - lows).prod(axis=1).sum()) - shared)


def _doubt_repeated(flats: list[Found]) -> list[Found]:
    """Every card and noble exists once, so a second one must be a mistake."""
    seen: set[int] = set()
    result: list[Found] = []
    for spot in sorted(flats, key=lambda spot: spot.certainty, reverse=True):
        if spot.face in seen and not spot.is_back:
            spot = replace(spot, certainty=min(spot.certainty, _REPEATED))
        seen.add(spot.face)
        result.append(spot)
    return result


def arrange(found: list[Found], tiers: list[int]) -> list[list[int | None]]:
    """Puts cards into 3 rows of 4, from the lowest tier, as they lie on the table.

    `tiers` gives the tier of every card. Empty places end up on the right.
    """
    cards = [spot for spot in found if spot.kind == CARD and not spot.is_back]
    rows: list[list[int | None]] = []
    if cards:
        rightwards = np.sum([c.corners[1] - c.corners[0] for c in cards], axis=0)
    else:
        rightwards = np.array([1.0, 0.0])
    for tier in (1, 2, 3):
        row: dict[int, Found] = {}
        for card in cards:
            if tiers[card.face] == tier and len(row) < 4:
                row.setdefault(card.face, card)
        ordered = sorted(row.values(), key=lambda c: float(c.center @ rightwards))
        faces: list[int | None] = [card.face for card in ordered]
        rows.append(faces + [None] * (4 - len(faces)))
    return rows
