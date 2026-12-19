"""Measures how well photos are read, separately for cards, nobles and tokens."""

import argparse
import json
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from splendor_photos.components import CARDS, FIRST_NOBLE, FIRST_TOKEN, TOKENS
from splendor_photos.images import Image
from splendor_photos.reader import Found, PhotoReader, decode

from splendor_training.lab import REPOSITORY
from splendor_training.photos import components, scenes

_SURE = 0.8
"""The app marks anything less certain than this."""


@dataclass
class Contents:
    """What a photo shows."""

    cards: Counter[int] = field(default_factory=Counter[int])
    nobles: Counter[int] = field(default_factory=Counter[int])
    tokens: list[int] = field(default_factory=lambda: [0] * TOKENS)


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
            f"{name:<8} {share:6.1%} of {self.expected} right, "
            f"{self.wrong} wrong, {self.unmarked} of them not marked as uncertain"
        )


def evaluate(reader: PhotoReader, photos: Iterator[tuple[Image, Contents]]) -> str:
    cards, nobles, tokens = Tally(), Tally(), Tally()
    flawless = total = 0
    for photo, contents in photos:
        found = reader.read(photo)
        flats = [f for f in found if not f.is_token and not f.is_back]
        before = cards.wrong + nobles.wrong + tokens.wrong
        seen = [f for f in flats if f.face < CARDS]
        _compare(cards, contents.cards, seen)
        _compare(nobles, contents.nobles, [f for f in flats if f.face >= FIRST_NOBLE])
        _compare_tokens(tokens, contents.tokens, [f for f in found if f.is_token])
        expected = sum(contents.cards.values()) + sum(contents.nobles.values())
        wrong = cards.wrong + nobles.wrong + tokens.wrong - before
        flawless += wrong == 0 and len(flats) == expected
        total += 1
    lines = [cards.line("cards"), nobles.line("nobles"), tokens.line("tokens")]
    return "\n".join([*lines, f"photos   {flawless} of {total} without any mistake"])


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
    parts: components.Components, count: int
) -> Iterator[tuple[Image, Contents]]:
    """Scenes that were never used in training, as large as photos from a phone."""
    for seed in range(count):
        rng = np.random.default_rng([2**31, seed])
        photo, items = scenes.random_scene(rng, parts, (4096, 3072))
        contents = Contents()
        for item in items:
            if item.kind >= FIRST_TOKEN:
                contents.tokens[item.kind - FIRST_TOKEN] += item.count
            elif item.face >= FIRST_NOBLE:
                contents.nobles[item.face] += 1
            elif item.face < CARDS:
                contents.cards[item.face] += 1
        yield photo, contents


def real(folder: Path) -> Iterator[tuple[Image, Contents]]:
    """Photos with a JSON file of the same name that lists what they show."""
    for path in sorted(folder.glob("*.json")):
        photo = next(p for p in folder.glob(f"{path.stem}.*") if p != path)
        truth = json.loads(path.read_text())
        nobles = Counter(FIRST_NOBLE + int(noble) for noble in truth["nobles"])
        yield (
            decode(photo.read_bytes()),
            Contents(Counter(truth["cards"]), nobles, truth["tokens"]),
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--networks", type=Path, default=REPOSITORY / "models/photos")
    parser.add_argument("--photos", type=Path, help="folder with real photos")
    parser.add_argument("--parts", type=Path, help="pictures for composed photos")
    parser.add_argument("--count", type=int, default=100)
    options = parser.parse_args()
    if options.photos:
        photos = real(options.photos)
    elif options.parts:
        photos = composed(components.load(options.parts), options.count)
    else:
        parser.error("choose --photos or --parts")
    print(evaluate(PhotoReader(options.networks), photos))


if __name__ == "__main__":
    main()
