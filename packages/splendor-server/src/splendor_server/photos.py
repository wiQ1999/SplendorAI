"""Reads photos of a real table, if the networks for it are present."""

from functools import cache
from typing import Literal

from splendor_engine import CARDS
from splendor_photos.components import FIRST_BACK, FIRST_NOBLE, FIRST_TOKEN
from splendor_photos.reader import Found, PhotoReader, arrange, decode

from splendor_server.bots import MODELS
from splendor_server.schemas import PhotoPart, PhotoReading

LARGEST_PHOTO = 25_000_000
"""Bytes."""


@cache
def photo_reader() -> PhotoReader | None:
    try:
        return PhotoReader(MODELS / "photos")
    except FileNotFoundError:
        return None


def read_photo(reader: PhotoReader, data: bytes) -> PhotoReading:
    photo = decode(data)
    found = reader.read(photo)
    height, width = photo.shape[:2]
    return PhotoReading(
        width=width,
        height=height,
        parts=[_describe(part) for part in found],
        table=arrange(found, [card.tier for card in CARDS]),
    )


def _describe(part: Found) -> PhotoPart:
    kind: Literal["card", "back", "noble", "token"]
    if part.is_token:
        kind, number = "token", part.kind - FIRST_TOKEN
    elif part.is_back:
        kind, number = "back", part.face - FIRST_BACK + 1
    elif part.face >= FIRST_NOBLE:
        kind, number = "noble", part.face - FIRST_NOBLE
    else:
        kind, number = "card", part.face
    corners = [(float(x), float(y)) for x, y in part.corners]
    return PhotoPart(
        kind=kind,
        id=number,
        count=part.count,
        certainty=part.certainty,
        corners=corners,
    )
