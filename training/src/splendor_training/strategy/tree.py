"""Small decision trees that rate moves the way the strongest bot chooses them."""

from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict, cast

import lightgbm
import numpy as np
from numpy.typing import NDArray

from splendor_training.trees import Leaf, Split, Tree, export

type Floats = NDArray[np.float32]


class Rating(TypedDict):
    rating: int


class Question(TypedDict):
    feature: str
    limit: int
    up_to: "Node"
    above: "Node"


type Node = Question | Rating


@dataclass(frozen=True)
class Choices:
    """Every possible move of many decisions, one row for each move."""

    names: list[str]
    decisions: NDArray[np.int64]
    features: Floats
    shares: Floats
    """Part of the search that went into the move; they add up to 1 in a decision."""
    chances: Floats
    """Chance to win after the move, or -1 if the search did not try it."""

    @property
    def starts(self) -> NDArray[np.int64]:
        """The first row of each decision."""
        return np.flatnonzero(np.diff(self.decisions, prepend=-1))

    def part(self, rows: slice) -> "Choices":
        return Choices(
            self.names,
            self.decisions[rows],
            self.features[rows],
            self.shares[rows],
            self.chances[rows],
        )

    def stakes(self) -> NDArray[np.float64]:
        """What a careless move costs in each decision, as in VIPER (arXiv:1805.08328).

        The search leaves bad moves untried, so they count like the worst one it tried.
        """
        starts = self.starts
        sizes = np.diff(starts, append=len(self.chances))
        tried = np.where(self.chances < 0, 2, self.chances)
        worst = np.minimum.reduceat(tried, starts)
        best = np.maximum.reduceat(self.chances, starts)
        known = np.where(self.chances < 0, np.repeat(worst, sizes), self.chances)
        return (best - np.add.reduceat(known, starts) / sizes).astype(np.float64)


def load(path: Path, names: list[str]) -> Choices:
    rows = np.fromfile(path, dtype="<f4").reshape(-1, len(names) + 3)
    decisions = rows[:, 0].astype(np.int64)
    return Choices(names, decisions, rows[:, 1:-2], rows[:, -2], rows[:, -1])


def join(parts: list[Choices]) -> Choices:
    decisions: list[NDArray[np.int64]] = []
    first = 0
    for part in parts:
        decisions.append(part.decisions - part.decisions[0] + first)
        first = int(decisions[-1][-1]) + 1
    return Choices(
        parts[0].names,
        np.concatenate(decisions),
        np.concatenate([part.features for part in parts]),
        np.concatenate([part.shares for part in parts]),
        np.concatenate([part.chances for part in parts]),
    )


def split(choices: Choices, share: float = 0.1) -> tuple[Choices, Choices]:
    """Keeps the last games apart to check the trees."""
    starts = choices.starts
    edge = int(starts[int(len(starts) * (1 - share))])
    return choices.part(slice(None, edge)), choices.part(slice(edge, None))


def fit(choices: Choices, leaves: int) -> lightgbm.Booster:
    """One tree. Moves are compared with the best one of the same decision.

    Decisions in which a mistake costs more count more.
    """
    sizes = np.diff(choices.starts, append=len(choices.decisions))
    best = np.maximum.reduceat(choices.shares, choices.starts)
    target = choices.shares / np.maximum(np.repeat(best, sizes), 1e-6)
    stakes = choices.stakes()
    weight = np.repeat(stakes / stakes.mean() / sizes, sizes)
    data = lightgbm.Dataset(
        choices.features, target, weight=weight, feature_name=choices.names
    )
    options = {
        "objective": "regression",
        "learning_rate": 1.0,
        "num_leaves": leaves,
        "min_data_in_leaf": 500,
        "min_sum_hessian_in_leaf": 10.0,
        "num_threads": 6,
        "verbosity": -1,
        "seed": 1,
    }
    return lightgbm.train(options, data, 1)


def agreement(booster: lightgbm.Booster, choices: Choices) -> float:
    """How often the tree picks the favourite move of the bot. Ties count in part."""
    ratings = np.asarray(booster.predict(choices.features), np.float64)
    starts = choices.starts
    sizes = np.diff(starts, append=len(ratings))
    best = np.repeat(np.maximum.reduceat(ratings, starts), sizes)
    favourite = np.repeat(np.maximum.reduceat(choices.shares, starts), sizes)
    picked = ratings >= best - 1e-9
    right = picked & (choices.shares >= favourite)
    count = np.add.reduceat(picked.astype(np.int64), starts)
    return float((np.add.reduceat(right.astype(np.int64), starts) / count).mean())


def save(booster: lightgbm.Booster, path: Path) -> None:
    export(booster, path)


def outline(booster: lightgbm.Booster, names: list[str]) -> Node:
    """The tree as questions. Higher ratings, from 0 to 100, are better moves."""
    (tree,) = cast(list[Tree], booster.dump_model()["tree_info"])

    def describe(node: Split | Leaf) -> Node:
        if "leaf_value" in node:
            return {"rating": round(100 * node["leaf_value"])}
        return {
            "feature": names[node["split_feature"]],
            "limit": int(np.floor(node["threshold"])),
            "up_to": describe(node["left_child"]),
            "above": describe(node["right_child"]),
        }

    return describe(tree["tree_structure"])
