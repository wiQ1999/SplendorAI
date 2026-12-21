"""Finds out how the strongest bot plays and what its habits are worth.

Every step is skipped when its result exists, so an interrupted run can go on.
"""

import argparse
import json
from collections.abc import Callable, Iterator
from functools import partial
from pathlib import Path

from splendor_training import lab
from splendor_training.strategy import starts, statistics, tree

HABITS = (
    "reserving",
    "reserving-blind",
    "denying",
    "taking-pairs",
    "overflowing",
    "postponing-points",
    "postponing-cards",
    "buying-level-one",
    "building-late",
    "repeating-colors",
)
STYLES = ("nobles", "level-two", "level-three")
"""Habits that are a way to win. How much they are worth may depend on the start."""
STYLE_GAMES = 4000
PLAN_STEPS = (
    "winning",
    "blocking",
    "waiting",
    "reserving",
    "collecting",
    "hurrying",
    "colors",
    "nobles",
    "repeating",
)
TREE_SIZES = (4, 8, 16, 32, 64, 256)
PUPIL_SIZE = 32
LESSONS = 3
"""Rounds in which the tree plays and the bot corrects it."""
PLAYERS = (2, 3, 4)
STRENGTH_DEALS = {2: 200, 3: 2000, 4: 2000}
"""With two players every pair meets on each deal. Larger tables are drawn at random."""


def study(
    folder: Path, network: Path, games: int, iterations: int, lesson: int
) -> None:
    """Plays the games that everything else is learned from.

    From the second lesson on, the tree learned so far makes the moves in half of the
    seats, and the bot corrects it, so the tree also learns what to do after its own
    mistakes.
    """
    pupil = ["--pupil", f"rules,{folder / _pupil(lesson - 1)}"] if lesson else []
    names = lab.run(
        "study", "--evaluator", network, "--games", games, "--iterations", iterations,
        "--seed", 60_000_000 + 100_000 * lesson, *pupil,
        "--games-out", folder / f"games-{lesson}.jsonl",
        "--choices-out", folder / f"choices-{lesson}.bin",
    ).splitlines()[-1]  # fmt: skip
    (folder / f"choices-{lesson}.names").write_text(names)


def _choices(folder: Path, lesson: int) -> tree.Choices:
    names = (folder / f"choices-{lesson}.names").read_text().split(",")
    return tree.load(folder / f"choices-{lesson}.bin", names)


def _pupil(lesson: int) -> str:
    return f"pupil-{lesson}.safetensors"


def teach(folder: Path, lesson: int) -> None:
    """Fits the tree that takes part in the games of the next lesson."""
    lessons = tree.join([_choices(folder, i) for i in range(lesson + 1)])
    tree.save(tree.fit(lessons, PUPIL_SIZE), folder / _pupil(lesson))


def sum_up(folder: Path, result: Path) -> None:
    catalog = json.loads(lab.run("catalog"))
    games = statistics.load(folder / "games-0.jsonl")
    _write(result, statistics.summarize(games, catalog["cards"]))


def fit_trees(folder: Path, result: Path, deals: int) -> None:
    """Trees of several sizes, from easy to remember to strong."""
    parts = [tree.split(_choices(folder, lesson)) for lesson in range(LESSONS + 1)]
    training = tree.join([part for part, _ in parts])
    # Agreement is checked on games that the strongest bot played alone.
    check = parts[0][1]
    report: list[dict[str, object]] = []
    for leaves in TREE_SIZES:
        booster = tree.fit(training, leaves)
        path = folder / f"rules-{leaves}.safetensors"
        tree.save(booster, path)
        _write(folder / f"rules-{leaves}.json", tree.outline(booster, training.names))
        row: dict[str, object] = {
            "leaves": leaves,
            "agreement": tree.agreement(booster, check),
        }
        for opponent in ("greedy", "evolved"):
            row[f"wins_against_{opponent}"] = {
                count: lab.win_rate(f"rules,{path}", opponent, count, deals, seed=61)
                for count in PLAYERS
            }
        print(json.dumps(row), flush=True)
        report.append(row)
    _write(result, report)


def compare_strength(
    network: Path, folder: Path, result: Path, deals: dict[int, int]
) -> None:
    """Places the rules for people on one scale with the other bots."""
    bots = {
        "greedy": "greedy",
        "random": "random",
        "evolved": "evolved",
        "plan": "plan",
        **{f"tree-{n}": f"rules,{folder / f'rules-{n}.safetensors'}" for n in (8, 256)},
        "alphazero-instinct": f"policy,{network}",
        "alphazero": f"search,{network},400",
    }
    named = [part for item in bots.items() for part in ("--bot", "=".join(item))]
    report: dict[int, object] = {}
    for count in PLAYERS:
        out = folder / f"strength-{count}.json"
        lab.run(
            "tournament", *named, "--players", count, "--deals", deals[count],
            "--seed", 64, "--out", out,
        )  # fmt: skip
        report[count] = json.loads(out.read_text())
    _write(result, report)


def give_up_habits(network: Path, result: Path, deals: int, iterations: int) -> None:
    """Lets the bot play against itself, but with one habit forbidden."""
    bot = f"search,{network},{iterations}"
    report: dict[str, dict[int, dict[str, float]]] = {}
    for habit in HABITS:
        report[habit] = {
            count: lab.win_rate_with_margin(
                f"{bot},without={habit}", bot, count, deals, seed=62
            )
            for count in PLAYERS
        }
        print(habit, json.dumps(report[habit]), flush=True)
    _write(result, report)


def forbid_style(
    network: Path, iterations: int, style: str, count: int, path: Path
) -> None:
    """Records which starts suit the bot when it gives up one way to win."""
    bot = f"search,{network},{iterations}"
    unfinished = path.with_suffix(".part")
    lab.run(
        "duel", "--bot", f"{bot},without={style}", "--opponent", bot,
        "--players", count, "--deals", STYLE_GAMES // count, "--seed", 65_000_000,
        "--out", unfinished,
    )  # fmt: skip
    unfinished.rename(path)


def study_starts(folder: Path, result: Path) -> None:
    cards = json.loads(lab.run("catalog"))
    games = statistics.load(folder / "games-0.jsonl")
    styles = {
        style: {
            str(count): starts.load(folder / _style(style, count)) for count in PLAYERS
        }
        for style in STYLES
    }
    report = {
        "wishes": starts.wishes(games, cards["cards"]),
        "styles": starts.styles(styles, cards["cards"], cards["nobles"]),
    }
    _write(result, report)


def _style(style: str, count: int) -> str:
    return f"style-{style}-{count}.jsonl"


def leave_out_steps(result: Path, deals: int) -> None:
    """Plays the plan for people, whole and without each of its steps."""
    bots = {"whole": "plan", **{step: f"plan,without={step}" for step in PLAN_STEPS}}
    report = {
        name: {
            opponent: {
                count: lab.win_rate_with_margin(bot, opponent, count, deals, seed=66)
                for count in PLAYERS
            }
            for opponent in ("greedy", "evolved")
        }
        for name, bot in bots.items()
    }
    _write(result, report)


def _write(path: Path, content: object) -> None:
    path.write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    default = lab.REPOSITORY / "models/alphazero.safetensors"
    parser.add_argument("--network", type=Path, default=default)
    parser.add_argument("--folder", type=Path, default=lab.DATA / "strategy")
    parser.add_argument("--games", type=int, default=9000)
    parser.add_argument("--iterations", type=int, default=400)
    parser.add_argument("--deals", type=int, default=500)
    options = parser.parse_args()
    folder: Path = options.folder
    folder.mkdir(parents=True, exist_ok=True)
    for name, step in _steps(options, folder, options.network.resolve()):
        if not (folder / name).exists():
            print(f"{name}…", flush=True)
            step()


def _steps(
    options: argparse.Namespace, folder: Path, network: Path
) -> Iterator[tuple[str, Callable[[], None]]]:
    games: int = options.games
    deals: int = options.deals
    iterations: int = options.iterations
    for lesson in range(LESSONS + 1):
        if lesson:
            yield _pupil(lesson - 1), partial(teach, folder, lesson - 1)
        count = games // 3 if lesson else games
        play = partial(study, folder, network, count, iterations, lesson)
        yield f"choices-{lesson}.names", play
    yield "statistics.json", partial(sum_up, folder, folder / "statistics.json")
    yield "worth.json", partial(_worth, network, folder / "worth.json", games)
    yield "trees.json", partial(fit_trees, folder, folder / "trees.json", deals)
    for style in STYLES:
        for count in PLAYERS:
            path = folder / _style(style, count)
            play = partial(forbid_style, network, iterations, style, count, path)
            yield path.name, play
    yield "starts.json", partial(study_starts, folder, folder / "starts.json")
    yield "plan.json", partial(leave_out_steps, folder / "plan.json", 3000)
    strength = folder / "strength.json"
    yield (
        strength.name,
        partial(compare_strength, network, folder, strength, STRENGTH_DEALS),
    )
    habits = folder / "habits.json"
    yield habits.name, partial(give_up_habits, network, habits, deals, iterations)


def _worth(network: Path, result: Path, games: int) -> None:
    lab.run(
        "worth", "--network", network, "--games", games, "--seed", 63_000_000,
        "--out", result,
    )  # fmt: skip


if __name__ == "__main__":
    main()
