"""Divides a map of the table into the shared board and what each player has."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from itertools import combinations, product
from math import dist, hypot

import numpy as np
from numpy.typing import NDArray

from splendor_photos.components import (
    CARD,
    FIRST_BACK,
    FIRST_TOKEN,
    GOLD_SUPPLY,
    NOBLE,
    SUPPLY,
    TOKENS,
)
from splendor_photos.stitch import Placed, Vectors

_GOLD = FIRST_TOKEN + TOKENS - 1
_COLUMNS = 4
_ROWS = 3
_IN_PLACE = 25.0
"""Millimetres between a card on the board and its place in a perfect grid."""
_OUT_OF_LINE = 0.35
"""How far a card may lie from its row, as a part of the distance between rows."""
_LEAST_ON_BOARD = 4
_UNTIDY_DECK = 40.0
_BESIDE = 130.0
"""How far from the cards the nobles may lie."""
_TOGETHER = 90.0
"""Things closer than this, in millimetres, belong to one player."""
_NEAR_CARDS = 90.0
_AWAY = 150.0
"""Tokens and nobles further than this from the things of players are nobody's."""
_OTHER_WAY = 100.0
"""Cards that face different sides of the table seem this much further apart."""
_ACROSS = 300.0
_TOKENS_TOGETHER = 25.0
_HOLE_IN_BANK = 90.0
_COLORS_OF_BANK = 5
_MOST_TOKENS = 10
_DOUBTFUL = 0.5
_CORRECTED = 0.7
_WORTH_CORRECTING = 3.5
"""Logarithm of how many times less likely a corrected count may be."""


@dataclass(frozen=True)
class Table:
    parts: list[Placed]
    """Each deck once, and nothing that lies far from the game, e.g. in its box."""
    owners: list[int | None]
    """The player who has each part, clockwise from the bottom, or nobody."""
    board: list[list[int | None]]
    """Index of the part in each place, in rows from the lowest tier.

    A card of another tier that lies in a row is kept there, as it is a mistake."""


def divide(parts: list[Placed], players: int, tiers: list[int]) -> Table:
    """`tiers` gives the tier of every card."""
    grid = _find_board(parts, tiers)
    board = grid.slots if grid else _empty_board()
    shared = {i for row in board for i in row if i is not None}
    if grid:
        shared |= grid.decks
        shared |= _unclaimed_nobles(parts, shared)
    repeated = grid.under_decks if grid else set[int]()
    rest = [i for i in range(len(parts)) if i not in shared | repeated]
    bank = _bank(parts, rest, shared)
    rest = [i for i in rest if i not in bank]
    outline = grid.outline if grid else None
    groups, strays = _players(parts, rest, players, outline)
    middle = grid.outline.mean(axis=0) if grid else _middle(parts)
    owners: list[int | None] = [None] * len(parts)
    for seat, group in enumerate(_clockwise(parts, groups, middle)):
        for i in group:
            owners[i] = seat
    kept = [i for i in range(len(parts)) if i not in strays | repeated]
    owners = [owners[i] for i in kept]
    places = {old: new for new, old in enumerate(kept)}
    board = [[None if i is None else places[i] for i in row] for row in board]
    return Table(_balance([parts[i] for i in kept], owners, players), owners, board)


@dataclass(frozen=True)
class _Grid:
    slots: list[list[int | None]]
    decks: set[int]
    under_decks: set[int]
    """The same decks once more: a tall one seems to move between photos."""
    outline: Vectors


def _find_board(parts: list[Placed], tiers: list[int]) -> _Grid | None:
    """Looks for three rows of cards, one for each tier, with decks beside them."""
    whole = [i for i, part in enumerate(parts) if part.kind == CARD]
    cards = [i for i in whole if not parts[i].found.is_back]
    backs = [i for i in whole if parts[i].found.is_back]
    if len(cards) < _LEAST_ON_BOARD:
        return None
    places = np.stack([parts[i].center for i in cards])
    rows = np.array([tiers[parts[i].found.face] - 1 for i in cards])
    facing = np.stack([parts[i].up for i in cards])
    deck_places = np.array([parts[i].center for i in backs]).reshape(-1, 2)
    deck_rows = np.array([parts[i].found.face - FIRST_BACK for i in backs], int)

    best: tuple[float, NDArray[np.float64]] | None = None
    # Some card lies in the first two columns, so it is enough to start from those.
    steps = product(range(67, 100, 8), range(92, 125, 8), (0, 1), (1, -1))
    for step_x, step_y, slot, order in steps:
        for start in range(len(cards)):
            up = facing[start] * order
            # Screen coordinates: the right hand side of `up` with `y` pointing down.
            axes = np.stack([np.array([-up[1], up[0]]) * step_x, up * step_y])
            origin = places[start] - np.array([slot, rows[start]]) @ axes
            grid = np.vstack([axes, origin])
            score = _score(grid, places, rows, facing * order, deck_places, deck_rows)
            if best is None or score > best[0]:
                best = score, grid
    if best is None:
        return None
    grid = best[1]
    for _ in range(3):
        matched = _match(grid, places, rows)
        if len(matched) < _LEAST_ON_BOARD:
            return None
        known = np.array([[column, rows[i], 1] for i, column in matched.items()], float)
        if np.linalg.matrix_rank(known) == 3:
            goal = np.stack([places[i] for i in matched])
            grid = np.linalg.lstsq(known, goal, rcond=None)[0]

    slots = [_row(grid, places, rows, row) for row in range(_ROWS)]
    slots = [[None if i is None else cards[i] for i in row] for row in slots]
    tops = [backs[i] for i in _decks(grid, deck_places, deck_rows).values()]
    under = {
        i
        for i, part in enumerate(parts)
        for top in tops
        if part.found.face == parts[top].found.face
        and dist(part.center, parts[top].center) < _UNTIDY_DECK
    }
    corners = np.array([[-0.5, -0.5], [3.5, -0.5], [3.5, 2.5], [-0.5, 2.5]])
    outline = np.hstack([corners, np.ones((4, 1))]) @ grid
    for row, column in product(range(_ROWS), range(_COLUMNS)):
        if slots[row][column] is None:
            place = np.array([column, row, 1]) @ grid
            near = [i for i in cards if dist(parts[i].center, place) < _IN_PLACE]
            free = [i for i in near if not any(i in others for others in slots)]
            slots[row][column] = free[0] if free else None
    return _Grid(slots, set(tops), under - set(tops), outline)


def _row(
    grid: NDArray[np.float64], places: Vectors, rows: NDArray[np.int_], row: int
) -> list[int | None]:
    """Cards of one row. When one is missing, the others may lie between the columns."""
    across, along = (((places - grid[2]) @ axis) / (axis @ axis) for axis in grid[:2])
    aside = np.maximum(0, np.maximum(-across, across - _COLUMNS + 1))
    off = np.maximum(aside, np.abs(along - row))
    near = [int(i) for i in np.argsort(off) if rows[i] == row and off[i] < _OUT_OF_LINE]
    chosen = sorted(near[:_COLUMNS], key=lambda i: across[i])
    columns = min(
        combinations(range(_COLUMNS), len(chosen)),
        key=lambda columns: float(np.abs(across[chosen] - columns).sum()),
    )
    result: list[int | None] = [None] * _COLUMNS
    for i, column in zip(chosen, columns, strict=True):
        result[column] = i
    return result


def _empty_board() -> list[list[int | None]]:
    return [[None] * _COLUMNS for _ in range(_ROWS)]


def _score(
    grid: NDArray[np.float64],
    places: Vectors,
    rows: NDArray[np.int_],
    facing: Vectors,
    deck_places: Vectors,
    deck_rows: NDArray[np.int_],
) -> float:
    columns = _columns(grid, places)
    off = _distance_to_slots(grid, places, rows, columns)
    towards_up: Vectors = facing @ grid[1] / hypot(*grid[1])
    fits = (np.abs(towards_up) > 0.9) & (columns >= 0) & (columns < _COLUMNS)
    worth = np.where(fits, np.maximum(0, 1 - (off / _IN_PLACE) ** 2), 0)
    best = np.zeros((_ROWS, _COLUMNS))
    inside = np.clip(columns, 0, _COLUMNS - 1)
    np.maximum.at(best, (rows, inside), worth)
    decks = _decks(grid, deck_places, deck_rows)
    return float(best.sum()) + 0.8 * len(decks)


def _columns(grid: NDArray[np.float64], places: Vectors) -> NDArray[np.int_]:
    step = float(grid[0] @ grid[0])
    across: Vectors = (places - grid[2]) @ grid[0] / step
    return np.round(across).astype(int)


def _distance_to_slots(
    grid: NDArray[np.float64],
    places: Vectors,
    rows: NDArray[np.int_],
    columns: NDArray[np.int_],
) -> NDArray[np.float64]:
    slots: Vectors = columns[:, None] * grid[0] + rows[:, None] * grid[1] + grid[2]
    return np.linalg.norm(places - slots, axis=1)


def _match(
    grid: NDArray[np.float64], places: Vectors, rows: NDArray[np.int_]
) -> dict[int, int]:
    """The column of each card that lies on the board."""
    columns = _columns(grid, places)
    off = _distance_to_slots(grid, places, rows, columns)
    taken = set[tuple[int, int]]()
    result: dict[int, int] = {}
    for i in np.argsort(off):
        slot = (int(rows[i]), int(columns[i]))
        is_inside = 0 <= slot[1] < _COLUMNS and off[i] < _IN_PLACE
        if is_inside and slot not in taken:
            taken.add(slot)
            result[int(i)] = slot[1]
    return result


def _decks(
    grid: NDArray[np.float64], places: Vectors, rows: NDArray[np.int_]
) -> dict[int, int]:
    """For each tier, the nearest back on either end of its row."""
    if not len(places):
        return {}
    across = (places - grid[2]) @ grid[0] / float(grid[0] @ grid[0])
    along = (places - grid[2]) @ grid[1] / float(grid[1] @ grid[1])
    aside = np.minimum(np.abs(across + 1), np.abs(across - _COLUMNS))
    off = np.hypot(aside, 2 * (along - rows))
    nearest: dict[int, int] = {}
    for i in np.argsort(off):
        if off[i] < 0.8:
            nearest.setdefault(int(rows[i]), int(i))
    return nearest


def _outline(part: Placed) -> Vectors:
    """Points along the edges of a part."""
    corners = part.found.corners.astype(np.float64)
    after = np.roll(corners, -1, axis=0)
    shares = np.linspace(0, 1, 5)[:-1, None, None]
    return (corners * (1 - shares) + after * shares).reshape(-1, 2)


def _gap(one: Vectors, other: Vectors) -> float:
    return float(np.linalg.norm(one[:, None] - other[None], axis=2).min())


def _unclaimed_nobles(parts: list[Placed], shared: set[int]) -> set[int]:
    """Nobles lie in a row next to the board, unless a player has them."""
    board = np.vstack([_outline(parts[i]) for i in shared])
    held = [
        _outline(part)
        for i, part in enumerate(parts)
        if i not in shared and part.kind != NOBLE and not part.found.is_token
    ]
    nobles = [i for i, part in enumerate(parts) if part.kind == NOBLE]
    rows = _linked(
        nobles, lambda i, j: _gap(_outline(parts[i]), _outline(parts[j])), 45.0
    )
    result = set[int]()
    for row in rows:
        points = np.vstack([_outline(parts[i]) for i in row])
        to_board = _gap(points, board)
        to_player = min((_gap(points, other) for other in held), default=np.inf)
        if to_board < _BESIDE and (to_board <= to_player or len(row) > 1):
            result.update(row)
    return result


def _bank(parts: list[Placed], rest: list[int], shared: set[int]) -> set[int]:
    """Tokens that nobody has: more than a player may keep, or closer to the board."""
    points = {i: _outline(parts[i]) for i in rest}
    board = [_outline(parts[i]) for i in shared]
    held = [points[i] for i in rest if _is_solid(parts[i])]

    def nearest(group: list[int], others: list[Vectors]) -> float:
        own = np.vstack([points[i] for i in group])
        return min((_gap(own, other) for other in others), default=np.inf)

    def total(group: list[int]) -> int:
        return sum(parts[i].found.count for i in group)

    tokens = [i for i in rest if not _is_solid(parts[i])]
    groups = _linked(tokens, lambda i, j: _gap(points[i], points[j]), _TOKENS_TOGETHER)
    likely = [
        group
        for group in groups
        if total(group) > _MOST_TOKENS
        or len({parts[i].kind for i in group}) >= _COLORS_OF_BANK
        and nearest(group, board) < nearest(group, held)
    ]
    if not likely:
        return set()
    bank = max(likely, key=total)
    others = [group for group in groups if group is not bank]
    for group in sorted(others, key=lambda g: nearest(g, [points[i] for i in bank])):
        # An empty place of one color may divide the bank.
        away = nearest(group, [points[i] for i in bank])
        if away < _HOLE_IN_BANK and away < nearest(group, held):
            bank = bank + group
    return set(bank)


def _linked(
    items: list[int], gap: Callable[[int, int], float], limit: float
) -> list[list[int]]:
    """Groups in which each thing is close to some other one."""
    groups: list[list[int]] = []
    for item in items:
        near = [group for group in groups if any(gap(item, i) < limit for i in group)]
        groups = [group for group in groups if group not in near]
        groups.append([item, *(i for group in near for i in group)])
    return groups


def _is_solid(part: Placed) -> bool:
    return not part.found.is_token


def _players(
    parts: list[Placed], rest: list[int], players: int, board: Vectors | None
) -> tuple[list[list[int]], set[int]]:
    """Groups with the things of each player, and what is nobody's.

    Cards say more about where players sit than tokens, so they are divided first.
    """
    points = {i: _outline(parts[i]) for i in rest}
    cards = [i for i in rest if _is_solid(parts[i]) and parts[i].kind != NOBLE]
    nobles = [i for i in rest if parts[i].kind == NOBLE]
    # Nobody has a noble without cards.
    earned = [
        i for i in nobles if any(_gap(points[i], points[j]) < _AWAY for j in cards)
    ]
    strays = set(nobles) - set(earned)
    groups = _groups(parts, cards + earned, players, board)

    def nearest(stack: list[int]) -> tuple[float, int]:
        return min(
            (
                min(
                    _gap(points[i], points[j])
                    + _ACROSS * _crosses(parts[i].center, parts[j].center, board)
                    for i in stack
                    for j in group
                ),
                place,
            )
            for place, group in enumerate(groups)
        )

    tokens = [i for i in rest if not _is_solid(parts[i])]
    stacks = _linked(tokens, lambda i, j: _gap(points[i], points[j]), _TOKENS_TOGETHER)
    if not groups:
        return _groups(parts, tokens, players, board), strays
    limit = _AWAY if len(groups) == players else _NEAR_CARDS
    while stacks:
        (distance, place), stack = min((nearest(stack), stack) for stack in stacks)
        if distance > limit:
            break
        groups[place] += stack
        stacks.remove(stack)
    others = [i for stack in stacks for i in stack]
    if len(groups) == players:
        return groups, strays | set(others)
    return groups + _groups(parts, others, players - len(groups), board), strays


def _groups(
    parts: list[Placed], rest: list[int], players: int, board: Vectors | None
) -> list[list[int]]:
    """Joins the closest things until there is at most one group for each player."""
    groups = [[i] for i in rest]
    points = {i: _outline(parts[i]) for i in rest}
    gaps: dict[tuple[int, int], float] = {}
    for a, i in enumerate(rest):
        for j in rest[a + 1 :]:
            gap = _gap(points[i], points[j])
            gap += _ACROSS * _crosses(parts[i].center, parts[j].center, board)
            gaps[i, j] = gaps[j, i] = gap

    def distance(one: list[int], other: list[int]) -> float:
        gap = min(gaps[i, j] for i in one for j in other)
        ways = [_facing(parts, group) for group in (one, other)]
        if ways[0] is not None and ways[1] is not None and ways[0] @ ways[1] < 0.6:
            gap += _OTHER_WAY
        return gap

    while len(groups) > 1:
        pairs = [(a, b) for a in range(len(groups)) for b in range(a)]
        a, b = min(pairs, key=lambda pair: distance(groups[pair[0]], groups[pair[1]]))
        is_enough = len(groups) <= players
        if is_enough and distance(groups[a], groups[b]) > _TOGETHER:
            break
        groups[b] += groups.pop(a)
    return groups


def _facing(parts: list[Placed], group: list[int]) -> Vectors | None:
    ways = [
        parts[i].up for i in group if _is_solid(parts[i]) and parts[i].kind != NOBLE
    ]
    if not ways:
        return None
    mean = np.mean(ways, axis=0)
    return mean / max(float(np.linalg.norm(mean)), 1e-6)


def _crosses(start: Vectors, end: Vectors, board: Vectors | None) -> bool:
    """Whether a straight line between two places passes over the board."""
    if board is None:
        return False
    along = np.linspace(start, end, 12)[:, None] - board[None]
    edges = np.roll(board, -1, axis=0) - board
    side = edges[:, 0] * along[..., 1] - edges[:, 1] * along[..., 0]
    inside = (side > 0).all(axis=1) | (side < 0).all(axis=1)
    return int(inside.sum()) >= 2


def _middle(parts: list[Placed]) -> Vectors:
    if not parts:
        return np.zeros(2)
    points = np.vstack([part.found.corners for part in parts]).astype(np.float64)
    return (points.min(axis=0) + points.max(axis=0)) / 2


def _clockwise(
    parts: list[Placed], groups: list[list[int]], middle: Vectors
) -> list[list[int]]:
    """In the order of turns, starting from whoever sits nearest to the bottom."""

    def turn(group: list[int]) -> float:
        x, y = np.mean([parts[i].center for i in group], axis=0) - middle
        return float(np.arctan2(y, x) - np.pi / 2) % (2 * np.pi)

    if not groups:
        return []
    ordered = sorted(groups, key=turn)
    away = [min(turn(g), 2 * np.pi - turn(g)) for g in ordered]
    first = int(np.argmin(away))
    return ordered[first:] + ordered[:first]


def _balance(
    parts: list[Placed], owners: list[int | None], players: int
) -> list[Placed]:
    """Corrects counts so that each color adds up to the tokens in the game.

    Without the bank in view it is only known that there cannot be more of them.
    """
    result = parts.copy()
    tokens = [i for i, part in enumerate(parts) if part.found.is_token]
    has_bank = any(owners[i] is None for i in tokens)
    for kind in {parts[i].kind for i in tokens}:
        stacks = [i for i in tokens if parts[i].kind == kind]
        supply = GOLD_SUPPLY if kind == _GOLD else SUPPLY[players]
        total = sum(parts[i].found.count for i in stacks)
        if total == supply or (total < supply and not has_bank):
            continue
        counts = _most_likely([parts[i].found.counts for i in stacks], supply, has_bank)
        for place, i in enumerate(stacks):
            found = parts[i].found
            if counts is None:
                found = replace(found, certainty=min(found.certainty, _DOUBTFUL))
            elif counts[place] != found.count:
                certainty = min(found.certainty, _CORRECTED)
                found = replace(found, count=counts[place], certainty=certainty)
            result[i] = replace(parts[i], found=found)
    return result


def _most_likely(
    stacks: list[tuple[float, ...]], supply: int, exactly: bool
) -> list[int] | None:
    """Counts that fit the supply, unless all of them contradict the photos."""
    best: dict[int, tuple[float, list[int]]] = {0: (0.0, [])}
    for chances in stacks:
        after: dict[int, tuple[float, list[int]]] = {}
        for total, (worth, counts) in best.items():
            for count, chance in enumerate(chances, 1):
                new = worth + float(np.log(max(chance, 1e-6)))
                if (
                    total + count <= supply
                    and new > after.get(total + count, (-np.inf, []))[0]
                ):
                    after[total + count] = new, [*counts, count]
        best = after
    if exactly:
        best = {supply: best[supply]} if supply in best else {}
    if not best:
        return None
    worth, counts = max(best.values(), key=lambda option: option[0])
    free = sum(float(np.log(max(max(chances), 1e-6))) for chances in stacks)
    return counts if free - worth < _WORTH_CORRECTING else None
