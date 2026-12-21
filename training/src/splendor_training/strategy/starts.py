"""Finds out what the cards and nobles at the start of a game change."""

import json
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import TypedDict

import numpy as np

from splendor_training.strategy.statistics import Card, Game, Start

EARLY_ROUNDS = 6

type Kind = tuple[int, int, tuple[int, ...]]
"""Level, points and cost of a card, without its colors."""


class Wish(TypedDict):
    """What players do with cards of one kind that lie on the table at the start."""

    level: int
    points: int
    cost: list[int]
    shown: int
    taken: float
    """Share of these cards that somebody bought or reserved in the early rounds."""
    reserved: float
    """Share of the taken cards that were reserved first."""
    bought: float


class Duel(TypedDict):
    deal: int
    seat: int
    start: Start
    reward: float


# Cards that cost few colors for their points.
_CHEAP_LEVEL_THREE: set[Kind] = {(3, 4, (7,)), (3, 5, (7, 3))}
_CHEAP_LEVEL_TWO: set[Kind] = {(2, 3, (6,)), (2, 2, (5,)), (2, 2, (4, 2, 1))}


def load(path: Path) -> list[Duel]:
    with path.open(encoding="utf-8") as lines:
        return [json.loads(line) for line in lines]


def kind_of(card: Card) -> Kind:
    cost = sorted((due for due in card["cost"] if due), reverse=True)
    return card["tier"], card["points"], tuple(cost)


def wishes(games: list[Game], cards: list[Card]) -> dict[str, list[Wish]]:
    """Kinds of cards for each number of players, the most wanted ones first."""
    groups: dict[int, list[Game]] = defaultdict(list)
    for game in games:
        groups[game["players"]].append(game)
    return {str(count): _wishes(groups[count], cards) for count in sorted(groups)}


def _wishes(games: list[Game], cards: list[Card]) -> list[Wish]:
    shown: dict[Kind, int] = defaultdict(int)
    taken: dict[Kind, int] = defaultdict(int)
    reserved: dict[Kind, int] = defaultdict(int)
    bought: dict[Kind, int] = defaultdict(int)
    for game in games:
        first: dict[int, str] = {}
        for turn in game["turns"]:
            if turn["card"] is not None and turn["round"] < EARLY_ROUNDS:
                first.setdefault(turn["card"], turn["move"])
        owned = {card for end in game["ends"] for card in end["cards"]}
        for card in (card for row in game["start"]["table"] for card in row):
            kind = kind_of(cards[card])
            shown[kind] += 1
            taken[kind] += card in first
            reserved[kind] += first.get(card, "").startswith("reserve")
            bought[kind] += card in owned
    found = [
        Wish(
            level=kind[0],
            points=kind[1],
            cost=list(kind[2]),
            shown=count,
            taken=taken[kind] / count,
            reserved=reserved[kind] / max(taken[kind], 1),
            bought=bought[kind] / count,
        )
        for kind, count in shown.items()
    ]
    return sorted(found, key=lambda wish: -wish["taken"])


def styles(
    duels: dict[str, dict[str, list[Duel]]], cards: list[Card], nobles: list[list[int]]
) -> dict[str, dict[str, dict[str, object]]]:
    """How often the bot wins without a style, also for two kinds of starts each."""

    def count_of(kinds: set[Kind], row: int) -> Callable[[Duel], int]:
        return lambda duel: sum(
            kind_of(cards[card]) in kinds for card in duel["start"]["table"][row]
        )

    def in_two_colors(duel: Duel) -> int:
        """Nobles that need two colors only, four of each."""
        needs = (nobles[index] for index in duel["start"]["nobles"])
        return sum(max(need) == 4 for need in needs)

    features: dict[str, Callable[[Duel], int]] = {
        "cheap level 3 cards": count_of(_CHEAP_LEVEL_THREE, 2),
        "cheap level 2 cards": count_of(_CHEAP_LEVEL_TWO, 1),
        "nobles in two colors": in_two_colors,
        "seat": lambda duel: duel["seat"],
    }
    return {
        style: {
            count: {
                **_rate([duel["reward"] for duel in games]),
                "by_start": {
                    name: _halves(games, feature) for name, feature in features.items()
                },
            }
            for count, games in by_count.items()
        }
        for style, by_count in duels.items()
    }


def _halves(games: list[Duel], feature: Callable[[Duel], int]) -> dict[str, object]:
    """Splits the games in two groups, as equal as possible."""
    values = np.array([feature(game) for game in games])
    rewards = np.array([game["reward"] for game in games])
    limits = np.unique(values)[1:]
    if len(limits) == 0:
        return {}
    limit = min(limits, key=lambda x: abs(float(np.mean(values >= x)) - 0.5))
    return {
        "limit": int(limit),
        "below": _rate(rewards[values < limit].tolist()),
        "from_limit": _rate(rewards[values >= limit].tolist()),
    }


def _rate(rewards: list[float]) -> dict[str, float]:
    share = float(np.mean(rewards))
    margin = 1.96 * float(np.std(rewards)) / len(rewards) ** 0.5
    return {"games": len(rewards), "win_rate": share, "win_rate_margin": margin}
