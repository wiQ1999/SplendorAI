import json
from pathlib import Path

import numpy as np

from splendor_training import lab
from splendor_training.strategy import publish, sheet, statistics, tree


def study(folder: Path) -> tuple[list[statistics.Game], tree.Choices]:
    output = lab.run(
        "study", "--evaluator", "evolved", "--games", 6, "--iterations", 20,
        "--threads", 2, "--games-out", folder / "games", "--choices-out", folder / "c",
    )  # fmt: skip
    choices = tree.load(folder / "c", output.splitlines()[-1].split(","))
    return statistics.load(folder / "games"), choices


def test_sums_up_games(tmp_path: Path) -> None:
    games, _ = study(tmp_path)
    cards = json.loads(lab.run("catalog"))["cards"]
    summary = statistics.summarize(games, cards)
    assert list(summary) == ["2", "3", "4"]
    for game in games:
        for end in game["ends"]:
            points = sum(cards[card]["points"] for card in end["cards"])
            assert end["points"] == points + 3 * len(end["nobles"])
    wins = summary["3"]["wins_by_seat"]
    assert isinstance(wins, list) and abs(float(np.sum(wins)) - 1) < 1e-5


def test_names_the_main_action_of_a_turn() -> None:
    names = {
        "take DSE": "take three",
        "take DD": "take pair",
        "take DS": "take fewer",
        "reserve 2/1": "reserve",
        "reserve 3/deck": "reserve blind",
        "buy 1/0": "buy from table",
        "buy hand/0": "buy reserved",
        "return D": None,
    }
    assert {move: statistics.kind_of(move) for move in names} == names


def test_a_tree_learns_which_moves_are_chosen(tmp_path: Path) -> None:
    rng = np.random.default_rng(1)
    count = 3000
    decisions = np.repeat(np.arange(count), 4)
    features = rng.integers(0, 5, (4 * count, 2)).astype(np.float32)
    ratings = features[:, 0].reshape(-1, 4)
    shares = (ratings == ratings.max(axis=1, keepdims=True)).astype(np.float32)
    shares /= shares.sum(axis=1, keepdims=True)
    choices = tree.Choices(
        ["good", "noise"], decisions, features, shares.ravel(), shares.ravel()
    )
    training, check = tree.split(choices)
    assert len(training.starts) + len(check.starts) == count
    booster = tree.fit(training, 5)
    assert tree.agreement(booster, check) > 0.97
    outline = tree.outline(booster, choices.names)
    assert "feature" in outline and outline["feature"] == "good"
    assert outline["limit"] == 3 and outline["above"] == {"rating": 100}
    tree.save(booster, tmp_path / "rules.safetensors")


def test_costly_decisions_count_more() -> None:
    decisions = np.array([0, 0, 0, 1, 1])
    chances = np.array([0.5, 0.2, -1, 0.5, 0.5], np.float32)
    nothing = np.zeros((5, 1), np.float32)
    choices = tree.Choices(["a"], decisions, nothing, nothing[:, 0], chances)
    assert np.allclose(choices.stakes(), [0.2, 0])
    joined = tree.join([choices, choices])
    assert joined.decisions.tolist() == [0, 0, 0, 1, 1, 2, 2, 2, 3, 3]


def test_trees_play(tmp_path: Path) -> None:
    _, choices = study(tmp_path)
    booster = tree.fit(choices, 4)
    path = tmp_path / "rules.safetensors"
    tree.save(booster, path)
    lab.run(
        "study", "--evaluator", "evolved", "--pupil", f"rules,{path}", "--games", 3,
        "--iterations", 20, "--games-out", tmp_path / "g",
        "--choices-out", tmp_path / "d",
    )  # fmt: skip
    assert 0 <= lab.win_rate(f"rules,{path}", "random", 2, 5, seed=1) <= 1


def test_plays_by_the_scoring_sheet(tmp_path: Path) -> None:
    _, choices = study(tmp_path)
    path = tmp_path / "sheet.safetensors"
    sheet.save(path, choices.names)
    assert lab.win_rate(f"rules,{path}", "random", 2, 20, seed=1) > 0.9


def test_publishes_a_short_form() -> None:
    def gain(round: int, gift: str) -> publish.Gain:
        return publish.Gain(
            players=2, round=round, gift=gift, gain=0.12345, margin=0.01, positions=9
        )

    worth = [gain(2, "card 7"), gain(2, "token 5"), gain(8, "card 7")]
    habits = {"reserving": {"2": {"win_rate": 0.43219, "win_rate_margin": 0.02}}}
    short = publish.short_form(habits, worth)
    assert short["cards"] == {"2": {"7": 0.1235}}
    assert short["tokens"] == {"2": {"5": 0.1235}}
    rates = {"win_rate": 0.4322, "win_rate_margin": 0.02}
    assert short["habits"] == {"reserving": {"2": rates}}
