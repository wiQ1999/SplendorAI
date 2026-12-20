"""Joins photos of one table into a map of it, as seen from above in millimetres."""

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import cast

import cv2
import numpy as np
from numpy.typing import NDArray

from splendor_photos.components import CARD, COVERED, NOBLE, TALLEST_STACK
from splendor_photos.images import Points
from splendor_photos.reader import Found

CARD_SIZE = (63.0, 88.0)
NOBLE_SIZE = (60.0, 60.0)
TOKEN_RADIUS = 21.4

_ROUNDS = 60
"""Fitting alternates between the photos and the shapes of the cards this many times."""
_OUTLIER = 12.0
"""Millimetres by which a wrongly found corner may be off without spoiling the fit."""
_SAME_CARD = 14.0
_SAME_FACE = 40.0
_SAME_STACK = 26.0
"""Things seen in two photos closer than this, in millimetres, are the same."""
_GAP = 120.0
"""Between photos that have nothing in common."""
_UNLIKELY = 0.02
_DOUBTFUL = 0.6
_DOUBTFUL_STACK = 0.4
"""Lower, as stacks are hard to see from afar. The person may remove a wrong one more
easily than notice that one is missing."""

type Vectors = NDArray[np.float64]


@dataclass(frozen=True)
class Placed:
    """Something on the table, put together from all photos that show it."""

    found: Found
    """What it is, with corners on the map."""
    places: tuple[Points | None, ...]
    """Where it was found in each photo."""

    @property
    def kind(self) -> int:
        return self.found.kind

    @property
    def center(self) -> Vectors:
        return self.found.corners.mean(axis=0).astype(np.float64)

    @property
    def up(self) -> Vectors:
        """The direction in which a card points, with the length 1."""
        corners = self.found.corners.astype(np.float64)
        along = corners[:2].mean(axis=0) - corners[2:].mean(axis=0)
        return along / max(float(np.linalg.norm(along)), 1e-6)


@dataclass
class _View:
    """One photo with its way to the map."""

    index: int
    parts: list[Found]
    to_map: Vectors

    def on_map(self, part: Found) -> Points:
        if not part.is_token:
            return _project(self.to_map, part.corners)
        # Only the bottom of a stack touches the table, so start from its near edge.
        low, high = part.corners.min(axis=0), part.corners.max(axis=0)
        near = np.array([(low[0] + high[0]) / 2, high[1]])
        step = np.array([0.0, (high[1] - low[1]) / 8])
        edge, further = _project(self.to_map, np.stack([near, near - step]))
        ahead: Points = further - edge
        away = ahead / max(float(np.linalg.norm(ahead)), 1e-6)
        signs = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]])
        return (edge + (away + signs) * TOKEN_RADIUS).astype(np.float32)


def stitch(photos: list[list[Found]]) -> list[Placed]:
    """The map is turned like the photo that shows the most.

    Photos that share no card or noble with the others end up beside them.
    """
    views = [_flatten(index, parts) for index, parts in enumerate(photos)]
    groups: list[list[_View]] = []
    waiting = sorted(views, key=lambda view: len(_landmarks(view)), reverse=True)
    while waiting:
        group: list[_View] = [waiting.pop(0)]
        while (place := _next_to_join(group, waiting)) is not None:
            group.append(waiting.pop(place))
        _refine(group)
        _turn_like_photo(group)
        groups.append(group)

    result: list[Placed] = []
    right = 0.0
    for group in groups:
        placed = _merge(group, len(photos))
        if not placed:
            continue
        points = np.vstack([part.found.corners for part in placed])
        shift = np.array([right - points[:, 0].min(), -points[:, 1].min()])
        for part in placed:
            corners = (part.found.corners + shift).astype(np.float32)
            result.append(replace(part, found=replace(part.found, corners=corners)))
        right += float(np.ptp(points[:, 0])) + _GAP
    return result


def _project(transform: Vectors, points: NDArray[np.floating]) -> Points:
    ones = np.ones((len(points), 1))
    x, y, depth = transform @ np.hstack([points, ones]).T
    depth = np.where(np.abs(depth) < 1e-9, 1e-9, depth)
    return np.stack([x / depth, y / depth], axis=1).astype(np.float32)


def _shape(part: Found) -> Points:
    width, height = NOBLE_SIZE if part.kind == NOBLE else CARD_SIZE
    signs = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]]) / 2
    return (signs * [width, height]).astype(np.float32)


def _moved(shapes: Points, targets: Points) -> Points:
    """Shapes turned and moved, but not stretched, to lie on the targets."""
    center = targets.mean(axis=-2, keepdims=True)
    away = targets - center
    cos = (shapes * away).sum(axis=(-2, -1))
    sin = (shapes[..., 0] * away[..., 1] - shapes[..., 1] * away[..., 0]).sum(axis=-1)
    length = np.maximum(np.hypot(cos, sin), 1e-9)
    turn = np.stack([cos, sin, -sin, cos], axis=-1) / length[..., None]
    turned = shapes @ turn.reshape(*turn.shape[:-1], 2, 2)
    return (turned + center).astype(np.float32)


def _flatten(index: int, parts: list[Found]) -> _View:
    """Finds the view from above in which all cards have their real size."""
    whole = [part for part in parts if part.kind in (CARD, NOBLE)]
    if not whole:
        return _View(index, parts, _scaled(parts))
    attempts: list[tuple[float, Vectors]] = []
    sure = sorted(whole, key=lambda part: part.certainty, reverse=True)
    for start in sure[:6]:
        first = cv2.getPerspectiveTransform(
            start.corners.astype(np.float32), _shape(start)
        )
        attempts.append(_fit(whole, first.astype(np.float64)))
    return _View(index, parts, min(attempts, key=lambda attempt: attempt[0])[1])


def _fit(parts: list[Found], to_map: Vectors) -> tuple[float, Vectors]:
    """Alternates between straightening the cards and improving the view."""
    source = np.vstack([part.corners for part in parts])
    shapes = np.stack([_shape(part) for part in parts])
    used = np.ones(len(source), bool)
    target = source
    for step in range(_ROUNDS):
        flat = _project(to_map, source)
        target = _moved(shapes, flat.reshape(-1, 4, 2)).reshape(-1, 2)
        if step == _ROUNDS // 2:
            error = np.linalg.norm(flat - target, axis=1)
            close = error < max(_OUTLIER / 2, 3 * float(np.median(error)))
            used = close if close.sum() >= 8 else used
        better = _homography(source[used], target[used])
        if better is None:
            return float("inf"), to_map
        to_map = better
    error = np.linalg.norm(_project(to_map, source) - target, axis=1)
    return float(np.median(error)), to_map


def _homography(source: Points, target: Points) -> Vectors | None:
    # The type says otherwise, but there may be no answer.
    found = cast(Vectors | None, cv2.findHomography(source, target, 0)[0])
    return None if found is None else found.astype(np.float64)


def _scaled(parts: list[Found]) -> Vectors:
    """Without cards to measure, assumes a photo straight from above."""
    widths = [float(np.ptp(part.corners[:, 0])) for part in parts if part.is_token]
    scale = 2 * TOKEN_RADIUS / float(np.median(widths)) if widths else 1.0
    return np.diag([scale, scale, 1.0])


def _landmarks(view: _View) -> dict[int, Found]:
    """Cards and nobles by which photos can be joined, as each exists only once."""
    whole = [
        part
        for part in view.parts
        if part.kind in (CARD, NOBLE) and not part.is_back and part.certainty > 0.4
    ]
    times = Counter(part.face for part in whole)
    return {part.face: part for part in whole if times[part.face] == 1}


def _next_to_join(group: list[_View], waiting: list[_View]) -> int | None:
    """Moves the photo with the most in common to its place on the map."""
    known: dict[int, Points] = {}
    for view in group:
        for face, part in _landmarks(view).items():
            known.setdefault(face, view.on_map(part))
    best: tuple[int, int, Vectors] | None = None
    for place, view in enumerate(waiting):
        shared = {f: p for f, p in _landmarks(view).items() if f in known}
        if not shared:
            continue
        here = np.stack([view.on_map(part) for part in shared.values()])
        there = np.stack([known[face] for face in shared])
        agreeing, move = _best_move(here, there)
        # A single card may be misread, so it must not be one of many that disagree.
        enough = agreeing >= 2 or len(shared) == 1
        if enough and (best is None or agreeing > best[0]):
            best = agreeing, place, move
    if best is None:
        return None
    _, place, move = best
    waiting[place].to_map = move @ waiting[place].to_map
    return place


def _best_move(here: NDArray[np.float32], there: NDArray[np.float32]):
    """The turn and shift on which most cards agree, and the number of them."""

    def move_of(chosen: NDArray[np.intp]) -> Vectors:
        source = here[chosen].reshape(-1, 2).astype(np.float64)
        target = there[chosen].reshape(-1, 2).astype(np.float64)
        middle, goal = source.mean(axis=0), target.mean(axis=0)
        u, _, vt = np.linalg.svd((source - middle).T @ (target - goal))
        turn = vt.T @ np.diag([1, np.linalg.det(vt.T @ u.T)]) @ u.T
        move = np.eye(3)
        move[:2, :2], move[:2, 2] = turn, goal - turn @ middle
        return move

    def agreeing(move: Vectors, limit: float) -> NDArray[np.intp]:
        places = _project(move, here.reshape(-1, 2)).reshape(here.shape)
        error = np.linalg.norm(places - there, axis=2).mean(axis=1)
        return np.flatnonzero(error < limit)

    moves = [move_of(np.array([i])) for i in range(len(here))]
    best = max((agreeing(move, 60.0) for move in moves), key=len)
    move = move_of(best)
    close = agreeing(move, 30.0)
    if len(close) >= 2:
        move = move_of(close)
    return len(close), move


def _refine(group: list[_View]) -> None:
    """Improves all photos of a group together, so that shared cards coincide."""
    if len(group) < 2:
        return
    landmarks = [_landmarks(view) for view in group]
    shared = Counter(face for marks in landmarks for face in marks)
    for _ in range(_ROUNDS):
        seen: dict[int, list[Points]] = {}
        for view, marks in zip(group, landmarks, strict=True):
            for face, part in marks.items():
                seen.setdefault(face, []).append(view.on_map(part))
        middle = {face: np.median(np.stack(all), axis=0) for face, all in seen.items()}
        for view, marks in zip(group, landmarks, strict=True):
            source, target = list[Points](), list[Points]()
            for face, part in marks.items():
                goal = _moved(_shape(part), middle[face].astype(np.float32))
                off = np.linalg.norm(view.on_map(part) - goal, axis=1).mean()
                if off < _OUTLIER or shared[face] == 1:
                    source.append(part.corners)
                    target.append(goal)
            if len(source) >= 2:
                better = _homography(np.vstack(source), np.vstack(target))
                view.to_map = view.to_map if better is None else better


def _turn_like_photo(group: list[_View]) -> None:
    """Puts the person who took the first photo at the bottom, with cards upright."""
    first = group[0]
    if not first.parts:
        return
    points = np.vstack([part.corners for part in first.parts])
    middle = points.mean(axis=0)
    reach = np.array([0, float(np.ptp(points[:, 1])) / 4 + 1])
    bottom, top = _project(first.to_map, np.stack([middle + reach, middle - reach]))
    angle = np.arctan2(*(top - bottom)[::-1]) + np.pi / 2
    edges = [view.on_map(p) for view in group for p in _landmarks(view).values()]
    if edges:
        tops = np.stack([corners[1] - corners[0] for corners in edges])
        off = np.arctan2(tops[:, 1], tops[:, 0]) - angle
        angle += np.angle(np.exp(4j * off).sum()) / 4
    cos, sin = np.cos(angle), np.sin(angle)
    turn = np.array([[cos, sin, 0], [-sin, cos, 0], [0, 0, 1]])
    for view in group:
        view.to_map = turn @ view.to_map


@dataclass
class _Sighting:
    part: Found
    corners: Points
    photo: int

    @property
    def spot(self) -> NDArray[np.floating]:
        """The top edge of a card stays in view even when another one covers it."""
        return (self.corners if self.part.is_token else self.corners[:2]).mean(axis=0)


def _merge(group: list[_View], photos: int) -> list[Placed]:
    clusters: list[list[_Sighting]] = []
    for view in group:
        sightings = [_Sighting(p, view.on_map(p), view.index) for p in view.parts]
        pairs = sorted(
            (distance + (not _is_alike(cluster, sighting)), i, j)
            for i, cluster in enumerate(clusters)
            for j, sighting in enumerate(sightings)
            if (distance := _distance(cluster, sighting)) < 1
        )
        used_clusters, used_sightings = set[int](), set[int]()
        for _, i, j in pairs:
            if i not in used_clusters and j not in used_sightings:
                clusters[i].append(sightings[j])
                used_clusters.add(i)
                used_sightings.add(j)
        clusters.extend(
            [sighting]
            for j, sighting in enumerate(sightings)
            if j not in used_sightings
        )
    agreed = [_agree(cluster, photos) for cluster in clusters]
    return [part for part in agreed if not _is_phantom(part, len(group))]


def _is_phantom(part: Placed, photos: int) -> bool:
    """Whether most photos deny that there is anything."""
    times = sum(place is not None for place in part.places)
    limit = _DOUBTFUL_STACK if part.found.is_token else _DOUBTFUL
    return part.found.certainty < limit and 2 * times < photos


def _distance(cluster: list[_Sighting], other: _Sighting) -> float:
    """Less than 1 for what may be the same thing."""
    if cluster[0].part.is_token != other.part.is_token:
        return float("inf")
    limit = _SAME_STACK if other.part.is_token else _SAME_CARD
    if not other.part.is_token and _is_alike(cluster, other):
        # Every card exists once, and the top of a tall deck seems to move when seen
        # from different sides. Covered cards in a column may look the same, though.
        limit = 1.4 * limit if other.part.kind == COVERED else _SAME_FACE
    spot = np.mean([sighting.spot for sighting in cluster], axis=0)
    return float(np.linalg.norm(spot - other.spot)) / limit


def _is_alike(cluster: list[_Sighting], other: _Sighting) -> bool:
    return any(
        (s.part.kind, s.part.face) == (other.part.kind, other.part.face)
        for s in cluster
    )


def _agree(cluster: list[_Sighting], photos: int) -> Placed:
    """What all photos together say about one thing."""
    places: list[Points | None] = [None] * photos
    for sighting in cluster:
        places[sighting.photo] = sighting.part.corners
    if cluster[0].part.is_token:
        return Placed(_agreed_stack(cluster), tuple(places))

    whole = [s for s in cluster if s.part.kind != COVERED] or cluster
    best = _most_certain([s.part for s in whole], key=lambda part: part.face)
    like_best = [s for s in whole if s.part.face == best.face]
    corners = np.median(np.stack([s.corners for s in like_best]), axis=0)
    shape = _moved(_shape(best), corners.astype(np.float32))
    return Placed(replace(best, corners=shape), tuple(places))


def _agreed_stack(cluster: list[_Sighting]) -> Found:
    color = _most_certain([s.part for s in cluster], key=lambda part: part.kind)
    chances = np.ones(TALLEST_STACK)
    for sighting in cluster:
        chances *= np.maximum(sighting.part.counts, _UNLIKELY)
    chances /= chances.sum()
    corners = np.mean([s.corners for s in cluster], axis=0).astype(np.float32)
    seen = max(s.part.certainty / max(s.part.counts) for s in cluster)
    return replace(
        color,
        corners=corners,
        count=int(chances.argmax()) + 1,
        counts=tuple(float(chance) for chance in chances),
        certainty=float(chances.max()) * min(seen, 1.0),
    )


def _most_certain(parts: list[Found], key: Callable[[Found], int]) -> Found:
    """The answer with the most support. Photos that disagree lower its certainty."""
    support: dict[int, float] = {}
    doubt: dict[int, float] = {}
    for part in parts:
        answer = key(part)
        support[answer] = support.get(answer, 0.0) + part.certainty
        doubt[answer] = doubt.get(answer, 1.0) * (1 - part.certainty)
    answer = max(support, key=lambda answer: support[answer])
    against = sum(value for other, value in support.items() if other != answer)
    certainty = (1 - doubt[answer]) * support[answer] / (support[answer] + against)
    alike = [part for part in parts if key(part) == answer]
    best = max(alike, key=lambda part: part.certainty)
    return replace(best, certainty=certainty)
