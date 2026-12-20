"""Gradient-boosted trees that predict the winner after every move.

The first trees learn from games of other bots. Later ones also learn from games in
which the earlier trees take some seats, so they see how their own choices end.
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
    teachers: str = "evolved"
    """Bots whose games are worth learning from, separated by spaces."""
    rounds: int = 4
    games: int = 40_000
    """New games in every round; the games of earlier rounds are kept."""
    trees: int = 500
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
    players = settings.teachers.split()
    for generation in range(1, settings.rounds + 1):
        model = folder / f"trees-{generation}.safetensors"
        if not model.exists():
            names = _play(run, settings, generation, players)
            paths = [run.samples_path(i) for i in range(1, generation + 1)]
            booster, report = _fit(settings, paths, names)
            export(booster, model)
            (folder / f"importance-{generation}.json").write_text(
                json.dumps(_importance(booster, names), indent=2) + "\n"
            )
            for count in (2, 3, 4):
                rate = lab.win_rate(f"trees,{model}", "evolved", count, 1000, seed=7)
                report[f"wins_{count}p"] = rate
            run.report(generation, report)
        # The trees take about half of the seats.
        players = settings.teachers.split()
        players += [f"trees,{model}"] * len(players)
        result.write_bytes(model.read_bytes())


def _play(
    run: Run, settings: Settings, generation: int, players: list[str]
) -> list[str]:
    """Saves described positions and returns the names of their features."""
    path = run.samples_path(generation)
    names_path = path.with_suffix(".names")
    if names_path.exists():
        return names_path.read_text().split(",")
    bots = [part for player in players for part in ("--bot", player)]
    output = lab.run(
        "positions", *bots, "--games", settings.games,
        "--random-share", settings.random_share,
        "--seed", generation * 10_000_000, "--out", path,
    )  # fmt: skip
    names = output.splitlines()[-1]
    names_path.write_text(names)
    return names.split(",")


def _load(paths: list[Path], width: int) -> tuple[NDArray[np.float32], ...]:
    """Features and rewards. Fills the result in place, as it can take several GB."""
    files = [np.memmap(p, dtype="<f4", mode="r").reshape(-1, width + 1) for p in paths]
    count = sum(len(file) for file in files)
    features = np.empty((count, width), dtype=np.float32)
    rewards = np.empty(count, dtype=np.float32)
    start = 0
    for file in files:
        end = start + len(file)
        features[start:end] = file[:, :-1]
        rewards[start:end] = file[:, -1]
        start = end
    return features, rewards


def _fit(
    settings: Settings, paths: list[Path], names: list[str]
) -> tuple[lightgbm.Booster, dict[str, float]]:
    features, rewards = _load(paths, len(names))
    count = len(rewards)
    # Whole games are held out, because positions of one game resemble each other.
    # The newest games come last, and they show the play that the trees have to judge.
    edge = count - count // 20
    options = {
        # Rewards are shares of a win, which this loss accepts.
        "objective": "cross_entropy",
        "learning_rate": settings.learning_rate,
        "num_leaves": settings.leaves,
        "min_data_in_leaf": 200,
        # Most features are small counts, so finer bins would only slow training down.
        "max_bin": 63,
        "feature_fraction": 0.7,
        "bagging_fraction": 0.7,
        "bagging_freq": 1,
        "num_threads": 6,
        "verbosity": -1,
        "seed": 1,
    }
    parameters = {"max_bin": options["max_bin"], "verbosity": -1}
    training = lightgbm.Dataset(
        features[:edge], rewards[:edge], feature_name=names, params=parameters
    )
    check = lightgbm.Dataset(features[edge:], rewards[edge:], reference=training)
    training.construct()
    check.construct()
    del features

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
    return booster, {"held_out_loss": loss, "samples": count}


def export(booster: lightgbm.Booster, path: Path) -> None:
    save_trees(cast(list[Tree], booster.dump_model()["tree_info"]), path)


def save_trees(trees: list[Tree], path: Path) -> None:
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
