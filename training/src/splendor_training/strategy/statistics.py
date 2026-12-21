"""Sums up how games of the strongest bot go."""

import json
from collections import Counter, defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import TypedDict

import numpy as np

type Number = float | int
type Summary = dict[str, object]

STAGES = ((1, 5), (6, 10), (11, 15), (16, 20), (21, 25), (26, 200))
"""Rounds that are counted together, first and last."""
_KINDS = (
    "take three",
    "take fewer",
    "take pair",
    "reserve",
    "reserve blind",
    "buy from table",
    "buy reserved",
)


class Card(TypedDict):
    tier: int
    bonus: int
    points: int
    cost: list[int]


class End(TypedDict):
    points: int
    cards: list[int]
    nobles: list[int]
    reserved: int
    tokens: int


class Turn(TypedDict):
    round: int
    seat: int
    move: str
    card: int | None
    tokens: int
    chance: float | None


class Start(TypedDict):
    table: list[list[int]]
    nobles: list[int]


class Game(TypedDict):
    players: int
    seed: int
    start: Start
    rounds: int
    finished: bool
    rewards: list[float]
    ends: list[End]
    turns: list[Turn]


def load(path: Path) -> list[Game]:
    with path.open(encoding="utf-8") as lines:
        return [json.loads(line) for line in lines]


def kind_of(move: str) -> str | None:
    """Names the main action of a turn. Returning tokens and nobles are none."""
    match move.split():
        case ["take", gems]:
            if len(gems) == 2 and gems[0] == gems[1]:
                return "take pair"
            return "take three" if len(gems) == 3 else "take fewer"
        case ["reserve", place]:
            return "reserve blind" if place.endswith("deck") else "reserve"
        case ["buy", place]:
            return "buy reserved" if place.startswith("hand") else "buy from table"
        case _:
            return None


def summarize(games: list[Game], cards: list[Card]) -> dict[str, Summary]:
    """One summary for each number of players."""
    groups: dict[int, list[Game]] = defaultdict(list)
    for game in games:
        groups[game["players"]].append(game)
    return {str(count): _summary(groups[count], cards) for count in sorted(groups)}


def _summary(games: list[Game], cards: list[Card]) -> Summary:
    seats = range(games[0]["players"])
    winners = [(g, s) for g in games for s in seats if g["rewards"][s] > 0]
    losers = [(g, s) for g in games for s in seats if g["rewards"][s] == 0]
    return {
        "games": len(games),
        "rounds": _spread([game["rounds"] for game in games]),
        "wins_by_seat": [
            _mean(game["rewards"][seat] for game in games) for seat in seats
        ],
        "winners": _players(winners, cards),
        "losers": _players(losers, cards),
        "stages": _stages(games, cards),
        "reservations": _reservations(games, cards),
        "first_purchase": _first_purchase(games, cards),
        "cards": _popularity(games, cards),
    }


def _players(places: list[tuple[Game, int]], cards: list[Card]) -> Summary:
    """Averages of those who won, or of those who did not."""
    ends = [game["ends"][seat] for game, seat in places]
    moves = [
        Counter(kind_of(turn["move"]) for turn in game["turns"] if turn["seat"] == seat)
        for game, seat in places
    ]
    from_level = [
        [
            sum(cards[i]["points"] for i in end["cards"] if cards[i]["tier"] == t)
            for end in ends
        ]
        for t in (1, 2, 3)
    ]
    return {
        "points": _mean(end["points"] for end in ends),
        "cards": _mean(len(end["cards"]) for end in ends),
        "cards_by_level": [
            _mean(sum(cards[i]["tier"] == t for i in end["cards"]) for end in ends)
            for t in (1, 2, 3)
        ],
        "cards_by_color": [
            _mean(sum(cards[i]["bonus"] == c for i in end["cards"]) for end in ends)
            for c in range(5)
        ],
        "points_by_level": [_mean(points) for points in from_level],
        "points_from_nobles": _mean(3 * len(end["nobles"]) for end in ends),
        "with_noble": _mean(len(end["nobles"]) > 0 for end in ends),
        "unused_reservations": _mean(end["reserved"] for end in ends),
        "moves": {kind: _mean(count[kind] for count in moves) for kind in _KINDS},
    }


def _stages(games: list[Game], cards: list[Card]) -> list[Summary]:
    """What players do in each part of the game."""
    result: list[Summary] = []
    for first, last in STAGES:
        turns = [
            (kind, turn)
            for game in games
            for turn in game["turns"]
            if first <= turn["round"] + 1 <= last and (kind := kind_of(turn["move"]))
        ]
        if not turns:
            continue
        kinds = Counter(kind for kind, _ in turns)
        levels = Counter(
            cards[turn["card"]]["tier"]
            for kind, turn in turns
            if kind.startswith("buy") and turn["card"] is not None
        )
        result.append(
            {
                "rounds": [first, last],
                "turns": len(turns),
                "moves": {kind: kinds[kind] / len(turns) for kind in _KINDS},
                "bought_levels": [
                    levels[tier] / max(levels.total(), 1) for tier in (1, 2, 3)
                ],
            }
        )
    return result


def _reservations(games: list[Game], cards: list[Card]) -> Summary:
    """When cards from the table are reserved, which ones, and what happens next."""
    rounds: list[int] = []
    waits: list[int] = []
    levels: Counter[int] = Counter()
    points: list[int] = []
    for game in games:
        bought = {
            (turn["seat"], turn["card"]): turn["round"]
            for turn in game["turns"]
            if kind_of(turn["move"]) == "buy reserved"
        }
        for turn in game["turns"]:
            card = turn["card"]
            if kind_of(turn["move"]) != "reserve" or card is None:
                continue
            rounds.append(turn["round"] + 1)
            levels[cards[card]["tier"]] += 1
            points.append(cards[card]["points"])
            if (end := bought.get((turn["seat"], card))) is not None:
                waits.append(end - turn["round"])
    count = max(len(rounds), 1)
    return {
        "count": len(rounds),
        "round": _spread(rounds),
        "levels": [levels[tier] / count for tier in (1, 2, 3)],
        "points": _mean(points),
        "bought": len(waits) / count,
        "rounds_until_bought": _mean(waits),
    }


def _first_purchase(games: list[Game], cards: list[Card]) -> Summary:
    rounds: list[int] = []
    levels: Counter[int] = Counter()
    for game in games:
        done: set[int] = set()
        for turn in game["turns"]:
            if turn["seat"] in done or not turn["move"].startswith("buy"):
                continue
            done.add(turn["seat"])
            rounds.append(turn["round"] + 1)
            if turn["card"] is not None:
                levels[cards[turn["card"]]["tier"]] += 1
    total = max(levels.total(), 1)
    return {
        "round": _spread(rounds),
        "levels": [levels[tier] / total for tier in (1, 2, 3)],
    }


def _popularity(games: list[Game], cards: list[Card]) -> list[Summary]:
    """How often each card is bought in a game, and how its buyers do."""
    players = games[0]["players"]
    bought: Counter[int] = Counter()
    won: Counter[int] = Counter()
    for game in games:
        for end, reward in zip(game["ends"], game["rewards"], strict=True):
            for card in end["cards"]:
                bought[card] += 1
                won[card] += reward  # pyright: ignore[reportArgumentType]
    return [
        {
            "id": card,
            "bought": bought[card] / len(games),
            # 1 means that buyers win as often as everyone else.
            "wins": won[card] * players / max(bought[card], 1),
        }
        for card in range(len(cards))
    ]


def _mean(values: Iterable[Number]) -> float:
    numbers = list(values)
    return float(np.mean(numbers)) if numbers else 0.0


def _spread(values: list[int]) -> Summary:
    if not values:
        return {}
    low, middle, high = np.percentile(values, [10, 50, 90])
    return {
        "mean": _mean(values),
        "low": float(low),
        "median": float(middle),
        "high": float(high),
    }
