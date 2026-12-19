"""Gradient-boosted trees that predict the winner after every move.

The first trees learn from games of the evolved heuristic. Later ones learn from games
of the previous trees, so each round improves on the play that it has seen.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict, cast

import lightgbm
import numpy as np
from numpy.typing import NDArray
from safetensors.numpy import save_file

from splendor_training import lab
from splendor_training.run import Run


@dataclass(frozen=True)
class Settings:
    rounds: int = 5
    games: int = 60_000
    trees: int = 300
    leaves: int = 63
    learning_rate: float = 0.08
    random_share: float = 0.05


class Leaf(TypedDict):
    leaf_value: float


class Split(TypedDict):
    split_feature: int
    threshold: float
    left_child: "Split | Leaf"
    right_child: "Split | Leaf"


class Tree(TypedDict):
    tree_structure: Split | Leaf


def train(settings: Settings, folder: Path, result: Path) -> None:
    run = Run(folder)
    players = ["evolved"]
    for generation in range(1, settings.rounds + 1):
        model = folder / f"trees-{generation}.safetensors"
        if not model.exists():
            values, names = _play(run, settings, generation, players)
            booster, report = _fit(settings, values, names)
            _export(booster, model)
            (folder / f"importance-{generation}.json").write_text(
                json.dumps(_importance(booster, names), indent=2) + "\n"
            )
            for count in (2, 3, 4):
                rate = lab.win_rate(f"trees,{model}", "evolved", count, 1000, seed=7)
                report[f"wins_{count}p"] = rate
            run.report(generation, report)
        players = [f"trees,{model}", f"trees,{model}", "evolved"]
        result.write_bytes(model.read_bytes())


def _play(
    run: Run, settings: Settings, generation: int, players: list[str]
) -> tuple[NDArray[np.float32], list[str]]:
    path = run.samples_path(generation)
    bots = [part for player in players for part in ("--bot", player)]
    output = lab.run(
        "positions", *bots, "--games", settings.games,
        "--random-share", settings.random_share,
        "--seed", generation * 10_000_000, "--out", path,
    )  # fmt: skip
    names = output.splitlines()[-1].split(",")
    values = np.fromfile(path, dtype="<f4").reshape(-1, len(names) + 1)
    path.unlink()
    return values, names


def _fit(
    settings: Settings, values: NDArray[np.float32], names: list[str]
) -> tuple[lightgbm.Booster, dict[str, float]]:
    # Whole games are held out, because positions of one game resemble each other.
    edge = len(values) // 20
    features, rewards = values[:, :-1], values[:, -1]
    training = lightgbm.Dataset(features[edge:], rewards[edge:], feature_name=names)
    check = lightgbm.Dataset(features[:edge], rewards[:edge], reference=training)
    options = {
        # Rewards are shares of a win, which this loss accepts.
        "objective": "cross_entropy",
        "learning_rate": settings.learning_rate,
        "num_leaves": settings.leaves,
        "min_data_in_leaf": 200,
        "feature_fraction": 0.7,
        "bagging_fraction": 0.7,
        "bagging_freq": 1,
        "num_threads": 6,
        "verbosity": -1,
        "seed": 1,
    }
    losses: dict[str, dict[str, list[float]]] = {}
    booster = lightgbm.train(
        options,
        training,
        settings.trees,
        valid_sets=[check],
        valid_names=["held_out"],
        callbacks=[lightgbm.record_evaluation(losses)],
    )
    loss = losses["held_out"]["cross_entropy"][-1]
    return booster, {"held_out_loss": loss, "samples": len(values)}


def _export(booster: lightgbm.Booster, path: Path) -> None:
    """Flattens all trees into lists of nodes; child `-n - 1` refers to leaf `n`."""
    features: list[int] = []
    thresholds: list[float] = []
    left: list[int] = []
    right: list[int] = []
    leaves: list[float] = []

    def add(node: Split | Leaf) -> int:
        if "leaf_value" in node:
            leaves.append(node["leaf_value"])
            return -len(leaves)
        index = len(features)
        features.append(node["split_feature"])
        thresholds.append(node["threshold"])
        left.append(0)
        right.append(0)
        left[index] = add(node["left_child"])
        right[index] = add(node["right_child"])
        return index

    trees = cast(list[Tree], booster.dump_model()["tree_info"])
    roots = [add(tree["tree_structure"]) for tree in trees]
    save_file(
        {
            "roots": np.array(roots, dtype=np.int32),
            "features": np.array(features, dtype=np.int32),
            "thresholds": np.array(thresholds, dtype=np.float32),
            "left": np.array(left, dtype=np.int32),
            "right": np.array(right, dtype=np.int32),
            "leaves": np.array(leaves, dtype=np.float32),
        },
        path,
    )


def _importance(booster: lightgbm.Booster, names: list[str]) -> dict[str, float]:
    gains = booster.feature_importance("gain")
    shares = {n: float(g / gains.sum()) for n, g in zip(names, gains, strict=True)}
    return dict(sorted(shares.items(), key=lambda item: -item[1]))
