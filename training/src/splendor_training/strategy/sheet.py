"""A short list of points with which a person can score moves at the table."""

from pathlib import Path

from splendor_training.trees import Leaf, Split, Tree, save_trees

SHEET = {
    "wins": 20,
    "buys": 6,
    "points_gained": 2,
    "nobles_nearer": 2,
    "gems_taken": 2,
    "points_of_card": 1,
    "points_ready_after": 1,
    "distance_to_valuable": -1,
}
"""Points for each unit.

Weights fitted to the choices of the strongest bot were rounded, then a few variants
played against simple bots."""

_HIGHEST = 16


def save(path: Path, names: list[str]) -> None:
    """Writes the sheet as trees with one question each, so the same bot can play it."""

    def step(name: str, above: int) -> Tree:
        nothing, points = Leaf(leaf_value=0), Leaf(leaf_value=SHEET[name])
        feature = names.index(name)
        question = Split(
            split_feature=feature,
            threshold=above + 0.5,
            left_child=nothing,
            right_child=points,
        )
        return Tree(tree_structure=question)

    steps = [step(name, above) for name in SHEET for above in range(_HIGHEST)]
    save_trees(steps, path)
