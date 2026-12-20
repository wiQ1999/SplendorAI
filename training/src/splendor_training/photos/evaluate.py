"""Measures how well photos are read, one by one and joined into tables."""

import argparse
import json
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import numpy as np
from splendor_photos.components import (
    COVERED,
    FIRST_BACK,
    FIRST_NOBLE,
    FIRST_TOKEN,
    TOKENS,
)
from splendor_photos.images import Image
from splendor_photos.reader import Found, PhotoReader, decode
from splendor_photos.stitch import stitch
from splendor_photos.zones import divide

from splendor_training import lab
from splendor_training.photos import components, scenes

type Kind = Literal["cards", "covered", "backs", "nobles"]
type Look = tuple[int, int, int]
"""Tier, bonus and points of a card."""

_KINDS: tuple[Kind, ...] = ("cards", "covered", "backs", "nobles")
_COLORS = ("diamond", "sapphire", "emerald", "ruby", "onyx", "gold")
_SHARED = "table"
_SURE = 0.8
"""The app marks anything less certain than this."""


@dataclass
class Contents:
    """What a photo shows, or what one player has."""

    flats: dict[Kind, Counter[int]] = field(
        default_factory=lambda: {kind: Counter[int]() for kind in _KINDS}
    )
    tokens: list[int] = field(default_factory=lambda: [0] * TOKENS)


@dataclass(frozen=True)
class Labelled:
    """A photo with the truth about it."""

    photo: Image
    contents: Contents
    owners: dict[str, Contents] = field(default_factory=dict[str, Contents])
    table: str | None = None
    """Photos with the same name show the same table."""


@dataclass
class Tally:
    expected: int = 0
    right: int = 0
    wrong: int = 0
    """Read although it is not there."""
    unmarked: int = 0
    """Wrong without any warning to the person."""

    def line(self, name: str) -> str:
        share = self.right / max(self.expected, 1)
        return (
            f"  {name:<8} {share:6.1%} of {self.expected} right, "
            f"{self.wrong} wrong, {self.unmarked} of them not marked as uncertain"
        )


class Score:
    def __init__(self) -> None:
        self._tallies: dict[str, Tally] = defaultdict(Tally)
        self._flawless = self._total = 0

    def add(self, expected: Contents, found: list[Found]) -> None:
        before = self._mistakes()
        for kind in _KINDS:
            seen = [part for part in found if _kind_of(part) == kind]
            _compare(self._tallies[kind], expected.flats[kind], seen)
        stacks = [part for part in found if part.is_token]
        _compare_tokens(self._tallies["tokens"], expected.tokens, stacks)
        self._flawless += self._mistakes() == before
        self._total += 1

    def report(self, title: str) -> str:
        lines = [tally.line(name) for name, tally in self._tallies.items()]
        summary = f"{title}: {self._flawless} of {self._total} without any mistake"
        return "\n".join([summary, *lines])

    def _mistakes(self) -> int:
        tallies = self._tallies.values()
        return sum(tally.wrong + tally.expected - tally.right for tally in tallies)


def evaluate(reader: PhotoReader, photos: Iterable[Labelled], looks: list[Look]) -> str:
    alone, joined = Score(), Score()
    tables: dict[str, list[tuple[Labelled, list[Found]]]] = defaultdict(list)
    for labelled in photos:
        found = reader.read(labelled.photo)
        alone.add(labelled.contents, found)
        if labelled.table is not None:
            tables[labelled.table].append((labelled, found))
    for views in tables.values():
        _add_table(joined, views, [tier for tier, _, _ in looks])
    reports = [alone.report("single photos")]
    if tables:
        reports.append(joined.report("shared boards and players on joined photos"))
    return "\n".join(reports)


def _add_table(
    score: Score, views: list[tuple[Labelled, list[Found]]], tiers: list[int]
) -> None:
    """Compares what each player has, whichever area of the map it is."""
    truth = _everything([labelled.owners for labelled, _ in views])
    players = [name for name in truth if name != _SHARED]
    table = divide(stitch([found for _, found in views]), max(len(players), 2), tiers)
    areas: dict[int | None, list[Found]] = defaultdict(list)
    for part, owner in zip(table.parts, table.owners, strict=True):
        areas[owner].append(part.found)
    score.add(truth[_SHARED], areas.pop(None, []))
    while players:
        pairs = [(name, area) for name in players for area in areas]
        if not pairs:
            score.add(truth[players.pop()], [])
            continue
        name, area = max(
            pairs, key=lambda pair: _in_common(truth[pair[0]], areas[pair[1]])
        )
        score.add(truth[name], areas.pop(area))
        players.remove(name)
    for found in areas.values():
        score.add(Contents(), found)


def _everything(views: list[dict[str, Contents]]) -> dict[str, Contents]:
    """Puts together what can be told from each photo of one table."""
    result: dict[str, Contents] = defaultdict(Contents)
    for owners in views:
        for name, seen in owners.items():
            known = result[name]
            for kind in _KINDS:
                known.flats[kind] |= seen.flats[kind]
            known.tokens = list(map(max, known.tokens, seen.tokens))
    return dict(result)


def _in_common(expected: Contents, found: list[Found]) -> int:
    flats = sum((expected.flats[kind] & _faces(found, kind)).total() for kind in _KINDS)
    colors = sum(
        expected.tokens[part.kind - FIRST_TOKEN] > 0 for part in found if part.is_token
    )
    return 3 * flats + colors


def _faces(found: list[Found], kind: Kind) -> Counter[int]:
    return Counter(part.face for part in found if _kind_of(part) == kind)


def _kind_of(part: Found) -> Kind | None:
    if part.is_token:
        return None
    if part.is_back:
        return "backs"
    if part.face >= FIRST_NOBLE:
        return "nobles"
    return "covered" if part.kind == COVERED else "cards"


def _compare(tally: Tally, expected: Counter[int], found: list[Found]) -> None:
    left = expected.copy()
    tally.expected += sum(expected.values())
    for part in sorted(found, key=lambda part: part.certainty, reverse=True):
        if left[part.face] > 0:
            left[part.face] -= 1
            tally.right += 1
        else:
            tally.wrong += 1
            tally.unmarked += part.certainty >= _SURE


def _compare_tokens(tally: Tally, expected: list[int], found: list[Found]) -> None:
    """A color counts as read when the sum of its stacks is exact."""
    for color, count in enumerate(expected):
        stacks = [part for part in found if part.kind == FIRST_TOKEN + color]
        seen = sum(stack.count for stack in stacks)
        if count or seen:
            tally.expected += 1
            tally.right += seen == count
            tally.wrong += seen != count
            sure = all(stack.certainty >= _SURE for stack in stacks)
            tally.unmarked += seen != count and sure


def composed(
    parts: components.Components, count: int, looks: list[Look]
) -> Iterator[Labelled]:
    """Scenes that were never used in training, as large as photos from a phone."""
    for seed in range(count):
        rng = np.random.default_rng([2**31, seed])
        photo, items = scenes.random_scene(rng, parts, (4096, 3072))
        contents = Contents()
        for item in items:
            if item.kind >= FIRST_TOKEN:
                contents.tokens[item.kind - FIRST_TOKEN] += item.count
            elif item.face >= FIRST_NOBLE:
                contents.flats["nobles"][item.face] += 1
            elif item.face >= FIRST_BACK:
                contents.flats["backs"][item.face] += 1
            elif item.kind == COVERED:
                contents.flats["covered"][looks.index(looks[item.face])] += 1
            else:
                contents.flats["cards"][item.face] += 1
        yield Labelled(photo, contents)


def real(photos: Path, labels: Path, looks: list[Look]) -> Iterator[Labelled]:
    """Photos with a JSON file of the same name that lists what they show."""
    for path in sorted(labels.glob("*.json")):
        photo = next(photos.rglob(f"{path.stem}.jp*g"), None)
        if photo is None:
            continue
        truth = json.loads(path.read_text(encoding="utf-8"))
        contents = Contents()
        owners: dict[str, Contents] = defaultdict(Contents)
        for part in truth["parts"]:
            if part["kind"] != "ignored":
                _add_label(contents, part, looks)
                _add_label(owners[part.get("owner") or _SHARED], part, looks)
        image = decode(photo.read_bytes())
        yield Labelled(image, contents, dict(owners), truth.get("table"))


def _add_label(contents: Contents, part: dict[str, object], looks: list[Look]) -> None:
    match part:
        case {"kind": "tokens", "color": str(color), "count": int(count)}:
            contents.tokens[_COLORS.index(color)] += count
        case {"kind": "noble", "id": int(noble)}:
            contents.flats["nobles"][FIRST_NOBLE + noble] += 1
        case {"kind": "deck" | "reserved", "level": int(level)}:
            contents.flats["backs"][FIRST_BACK + level - 1] += 1
        case {"covered": True, "could_be": [int(card), *_]}:
            contents.flats["covered"][looks.index(looks[card])] += 1
        case {"kind": "card", "id": int(card)}:
            contents.flats["cards"][card] += 1
        case _:
            raise ValueError(f"{part} does not describe any part of the game")


def card_looks() -> list[Look]:
    cards = json.loads(lab.run("catalog"))["cards"]
    return [(card["tier"], card["bonus"], card["points"]) for card in cards]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    models = lab.REPOSITORY / "models/photos"
    parser.add_argument("--networks", type=Path, default=models)
    parser.add_argument("--photos", type=Path, help="folder with real photos")
    parser.add_argument("--labels", type=Path, help="folder with what they show")
    parser.add_argument("--parts", type=Path, help="pictures for composed photos")
    parser.add_argument("--count", type=int, default=100)
    options = parser.parse_args()
    looks = card_looks()
    if options.photos and options.labels:
        photos = real(options.photos, options.labels, looks)
    elif options.parts:
        parts = components.load(options.parts)
        photos = composed(parts, options.count, looks)
    else:
        parser.error("choose --photos with --labels, or --parts")
    print(evaluate(PhotoReader(options.networks, looks), photos, looks))


if __name__ == "__main__":
    main()
