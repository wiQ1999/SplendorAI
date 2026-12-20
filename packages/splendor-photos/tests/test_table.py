from math import dist

import numpy as np
import pytest
from numpy.typing import NDArray
from splendor_photos.components import (
    CARD,
    COVERED,
    FIRST_BACK,
    FIRST_NOBLE,
    FIRST_TOKEN,
    NOBLE,
)
from splendor_photos.images import Points
from splendor_photos.reader import Found
from splendor_photos.stitch import CARD_SIZE, NOBLE_SIZE, TOKEN_RADIUS, stitch
from splendor_photos.zones import Table, divide

TIERS = [1] * 40 + [2] * 30 + [3] * 20
ABOVE = np.array([[2.0, 0, 300], [0, 2, 200], [0, 0, 1]])
FROM_SIDE = np.array([[1.6, 0.5, 900], [-0.3, 1.1, 800], [0.0001, -0.0006, 1]])


def flat(kind: int, face: int, x: float, y: float, turned: int = 0) -> Found:
    """`turned` counts quarters of a turn to the right."""
    width, height = NOBLE_SIZE if kind == NOBLE else CARD_SIZE
    signs = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]]) / 2
    angle = turned * np.pi / 2
    turn = np.array([[np.cos(angle), np.sin(angle)], [-np.sin(angle), np.cos(angle)]])
    corners = signs * [width, height] @ turn + [x, y]
    return Found(kind, corners.astype(np.float32), 0.9, face)


def stack(color: int, x: float, y: float, count: int, sure: float = 0.9) -> Found:
    signs = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]])
    corners = (signs * TOKEN_RADIUS + [x, y]).astype(np.float32)
    counts = [(1 - sure) / 6] * 7
    counts[count - 1] = sure
    kind = FIRST_TOKEN + color
    return Found(kind, corners, sure, count=count, counts=tuple(counts))


def board() -> list[Found]:
    parts = [
        flat(CARD, [0, 40, 70][row] + slot, 75 * slot, -100 * row)
        for row in range(3)
        for slot in range(4)
    ]
    parts += [flat(CARD, FIRST_BACK + row, -85, -100 * row) for row in range(3)]
    parts += [flat(NOBLE, FIRST_NOBLE + i, 40 + 70 * i, -290) for i in range(3)]
    return parts


def bottom_player() -> list[Found]:
    return [
        flat(CARD, 10, 60, 190),
        flat(COVERED, 16, 60, 165),
        flat(CARD, FIRST_BACK + 2, 205, 180),
        stack(0, 140, 190, 2),
    ]


def top_player() -> list[Found]:
    return [
        flat(CARD, 20, 100, -420, turned=2),
        flat(NOBLE, FIRST_NOBLE + 7, 190, -430),
        stack(3, 30, -420, 1),
    ]


def photo_of(parts: list[Found], camera: NDArray[np.float64]) -> list[Found]:
    def seen(points: Points) -> Points:
        x, y, depth = camera @ np.hstack([points, np.ones((len(points), 1))]).T
        return np.stack([x / depth, y / depth], axis=1).astype(np.float32)

    result: list[Found] = []
    for part in parts:
        corners = seen(part.corners)
        if part.is_token:
            low, high = corners.min(axis=0), corners.max(axis=0)
            corners = np.array([low, [high[0], low[1]], high, [low[0], high[1]]])
        corners = corners.astype(np.float32)
        result.append(
            Found(
                part.kind, corners, part.certainty, part.face, part.count, part.counts
            )
        )
    return result


def read(*photos: list[Found], players: int = 2) -> Table:
    return divide(stitch(list(photos)), players, TIERS)


def belongings(table: Table, seat: int | None) -> list[tuple[int, int, int]]:
    return sorted(
        (part.found.kind, part.found.face, part.found.count)
        for part, owner in zip(table.parts, table.owners, strict=True)
        if owner == seat
    )


def test_map_has_real_sizes_whatever_the_angle() -> None:
    (placed, *others) = stitch([photo_of(board(), FROM_SIDE)])
    corners = placed.found.corners
    assert abs(dist(corners[0], corners[1]) - 63) < 0.5
    distance = float(np.linalg.norm(others[0].center - placed.center))
    assert abs(distance - 75) < 1


def test_photos_complete_each_other() -> None:
    everything = board() + bottom_player() + top_player()
    near = photo_of(everything[:-3], ABOVE)
    far = photo_of(everything[3:], FROM_SIDE)
    parts = stitch([near, far])
    assert len(parts) == len(everything)
    seen_in = [sum(place is not None for place in part.places) for part in parts]
    assert seen_in.count(1) == 6


def test_photos_that_disagree_lower_the_certainty() -> None:
    misread = [*board()]
    misread[0] = flat(CARD, 33, 0, 0)
    alike = stitch([photo_of(board(), ABOVE)] * 2)
    mixed = stitch([photo_of(p, ABOVE) for p in (board(), board(), misread)])
    assert len(mixed) == len(alike) == len(board())
    first = next(part.found for part in mixed if part.found.face == 0)
    assert first.certainty < 0.8 < alike[0].found.certainty


def test_photo_with_nothing_in_common_lies_beside() -> None:
    parts = stitch([photo_of(board(), ABOVE), photo_of(top_player(), ABOVE)])
    assert len(parts) == len(board()) + len(top_player())
    edge = max(part.center[0] for part in parts[: len(board())])
    assert all(part.center[0] > edge for part in parts[len(board()) :])


@pytest.mark.parametrize("camera", [ABOVE, FROM_SIDE])
def test_divides_the_table(camera: NDArray[np.float64]) -> None:
    table = read(photo_of(board() + bottom_player() + top_player(), camera))
    faces = [
        [table.parts[i].found.face for i in row if i is not None] for row in table.board
    ]
    assert faces == [[0, 1, 2, 3], [40, 41, 42, 43], [70, 71, 72, 73]]
    assert len(belongings(table, None)) == len(board())
    assert belongings(table, 0) == [
        (CARD, 10, 1),
        (CARD, FIRST_BACK + 2, 1),
        (COVERED, 16, 1),
        (FIRST_TOKEN, -1, 2),
    ]
    assert [kind for kind, _, _ in belongings(table, 1)] == [
        CARD,
        NOBLE,
        FIRST_TOKEN + 3,
    ]


def test_tokens_beside_the_board_are_the_bank() -> None:
    bank = [stack(color, 330, -230 + 50 * color, 4) for color in range(5)]
    table = read(photo_of(board() + bottom_player() + bank, ABOVE))
    assert len(belongings(table, None)) == len(board()) + 5


def test_a_single_card_or_a_photo_of_nothing_is_no_board() -> None:
    assert read([]).parts == []
    table = read(photo_of(bottom_player(), ABOVE))
    assert table.board == [[None] * 4] * 3
    assert set(table.owners) == {0}


def test_tokens_in_the_box_belong_to_nobody() -> None:
    box = [stack(5, -420, 300, 4), stack(2, -420, 350, 2)]
    table = read(photo_of(board() + bottom_player() + top_player() + box, ABOVE))
    assert len(table.parts) == len(board()) + len(bottom_player()) + len(top_player())
    assert belongings(table, 1)[-1] == (FIRST_TOKEN + 3, -1, 1)


def test_a_noble_in_the_box_belongs_to_nobody() -> None:
    boxed = flat(NOBLE, FIRST_NOBLE + 9, 0, -560)
    table = read(photo_of(board() + bottom_player() + [boxed], ABOVE))
    assert len(table.parts) == len(board()) + len(bottom_player())


def test_three_cards_in_a_row_may_lie_between_the_columns() -> None:
    row = [flat(CARD, 40 + i, 37 + 75 * i, -100) for i in range(3)]
    cards = [part for part in board() if not 40 <= part.face < 50]
    table = read(photo_of([*cards, *row, *bottom_player()], ABOVE))
    faces = [table.parts[i].found.face for i in table.board[1] if i is not None]
    assert faces == [40, 41, 42]


def test_a_deck_that_seems_to_move_is_still_one() -> None:
    again = [
        flat(CARD, FIRST_BACK, -70, 25),
        flat(COVERED, FIRST_BACK + 1, -80, -75),
    ]
    table = read(photo_of(board() + again + bottom_player(), ABOVE))
    assert len(belongings(table, None)) == len(board())
    assert len(belongings(table, 0)) == len(bottom_player())


def test_mistakes_on_the_board_stay_in_view() -> None:
    spare = [flat(NOBLE, FIRST_NOBLE + i, 40 + 70 * i, -290) for i in (3, 4)]
    cards = [part for part in board() if part.face != 2]
    misplaced = flat(CARD, 44, 150, 0)
    table = read(photo_of([*cards, misplaced, *spare, *bottom_player()], ABOVE))
    place = table.board[0][2]
    assert place is not None and table.parts[place].found.face == 44
    shared = belongings(table, None)
    assert (CARD, 44, 1) in shared
    assert sum(kind == NOBLE for kind, _, _ in shared) == 5


def test_tokens_alone_show_where_players_sit() -> None:
    tokens = [stack(0, 120, 200, 1), stack(1, 170, 200, 1), stack(2, 100, -420, 2)]
    table = read(photo_of(board() + tokens, ABOVE))
    assert [len(belongings(table, seat)) for seat in (0, 1)] == [2, 1]


def test_what_only_one_photo_shows_is_doubted() -> None:
    photo = photo_of(board(), ABOVE)
    phantom = photo_of([stack(4, 330, 0, 4, sure=0.3)], ABOVE)
    assert len(stitch([photo + phantom, photo, photo])) == len(board())
    assert len(stitch([photo + phantom])) == len(board()) + 1
    likely = photo_of([stack(4, 330, 0, 4, sure=0.5)], ABOVE)
    assert len(stitch([photo + likely, photo, photo])) == len(board()) + 1


def test_counts_are_corrected_to_fit_the_game() -> None:
    bank = [stack(color, 330, -230 + 50 * color, 4) for color in range(5)]
    bank[0] = stack(0, 330, -230, 3, sure=0.5)
    table = read(photo_of(board() + bottom_player() + bank, ABOVE))
    white = {
        owner: part.found
        for part, owner in zip(table.parts, table.owners, strict=True)
        if part.kind == FIRST_TOKEN
    }
    assert (white[0].count, white[None].count) == (2, 2)
    assert white[None].certainty < 0.8


def test_certain_counts_that_do_not_fit_are_only_doubted() -> None:
    bank = [stack(color, 330, -230 + 50 * color, 4) for color in range(5)]
    bank[0] = stack(0, 330, -230, 4, sure=0.99)
    table = read(photo_of(board() + bottom_player()[:-1] + bank, ABOVE))
    assert all(part.found.certainty > 0.8 for part in table.parts)
    bank[0] = stack(0, 330, -230, 7, sure=0.999)
    table = read(photo_of(board() + bottom_player()[:-1] + bank, ABOVE))
    (wrong,) = [part.found for part in table.parts if part.kind == FIRST_TOKEN]
    assert wrong.count == 7 and wrong.certainty <= 0.5
