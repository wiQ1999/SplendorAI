"""Reads photos of a real table, if the networks for it are present."""

from functools import cache

import numpy as np
from splendor_engine import CARDS
from splendor_photos.components import (
    CARD,
    COVERED,
    FIRST_BACK,
    FIRST_NOBLE,
    FIRST_TOKEN,
    NOBLE,
)
from splendor_photos.images import Points
from splendor_photos.reader import Found, PhotoReader, decode
from splendor_photos.stitch import stitch
from splendor_photos.zones import divide

from splendor_server.bots import MODELS
from splendor_server.schemas import (
    Corners,
    MapPart,
    PartKind,
    PhotoPart,
    PhotoReading,
    TableMap,
)

LARGEST_PHOTO = 25_000_000
"""Bytes."""


@cache
def photo_reader() -> PhotoReader | None:
    looks = [(card.tier, card.bonus, card.points) for card in CARDS]
    try:
        return PhotoReader(MODELS / "photos", looks, threads=1)
    except FileNotFoundError:
        return None


def read_photo(reader: PhotoReader, data: bytes) -> PhotoReading:
    photo = decode(data)
    height, width = photo.shape[:2]
    parts = [_describe(part) for part in reader.read(photo)]
    return PhotoReading(width=width, height=height, parts=parts)


def join_photos(photos: list[PhotoReading], players: int) -> TableMap:
    """Puts photos of one table together and tells whose each thing is."""
    placed = stitch([[_restore(part) for part in photo.parts] for photo in photos])
    table = divide(placed, players, [card.tier for card in CARDS])
    slots = {
        index: (row, column)
        for row, cards in enumerate(table.board)
        for column, index in enumerate(cards)
        if index is not None
    }
    parts: list[MapPart] = []
    for index, (part, owner) in enumerate(zip(table.parts, table.owners, strict=True)):
        kind, number = _name(part.found)
        parts.append(
            MapPart(
                kind=kind,
                id=number,
                count=part.found.count,
                certainty=part.found.certainty,
                corners=_listed(part.found.corners),
                owner=owner,
                slot=slots.get(index),
                places=[p if p is None else _listed(p) for p in part.places],
            )
        )
    size = np.max([part.found.corners.max(axis=0) for part in placed] or [(0, 0)], 0)
    return TableMap(width=float(size[0]), height=float(size[1]), parts=parts)


def _describe(part: Found) -> PhotoPart:
    kind, number = _name(part)
    return PhotoPart(
        kind=kind,
        id=number,
        count=part.count,
        counts=list(part.counts),
        certainty=part.certainty,
        corners=_listed(part.corners),
    )


def _name(part: Found) -> tuple[PartKind, int]:
    if part.is_token:
        return "token", part.kind - FIRST_TOKEN
    if part.is_back:
        return "back", part.face - FIRST_BACK + 1
    if part.face >= FIRST_NOBLE:
        return "noble", part.face - FIRST_NOBLE
    return "covered" if part.kind == COVERED else "card", part.face


def _restore(part: PhotoPart) -> Found:
    """The opposite of `_describe`."""
    kind, face = {
        "card": (CARD, part.id),
        "covered": (COVERED, part.id),
        "back": (CARD, FIRST_BACK + part.id - 1),
        "noble": (NOBLE, FIRST_NOBLE + part.id),
        "token": (FIRST_TOKEN + part.id, -1),
    }[part.kind]
    corners = np.array(part.corners, np.float32)
    counts = tuple(part.counts)
    return Found(kind, corners, part.certainty, face, part.count, counts)


def _listed(corners: Points) -> Corners:
    return [(float(x), float(y)) for x, y in corners]
