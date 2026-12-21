"""Gathers the findings in a file for the repository and a short one for the app."""

import argparse
import json
from pathlib import Path
from typing import TypedDict

from splendor_training import lab
from splendor_training.strategy.starts import Wish

WANTED = 0.5
"""How often a card must be taken early to appear in the app."""
EARLY = 2
"""Round after which the value of cards and tokens is shown in the app."""


class Gain(TypedDict):
    players: int
    round: int
    gift: str
    gain: float
    margin: float
    positions: int


type WinRates = dict[str, dict[str, float]]
"""Win rate and its margin for each number of players."""


def short_form(
    habits: dict[str, WinRates],
    worth: list[Gain],
    wishes: dict[str, list[Wish]],
    plan: dict[str, dict[str, WinRates]],
) -> dict[str, object]:
    return {
        "habits": _all_rounded(habits),
        # Win rates against Greedy, whole and without each step.
        "plan": _all_rounded({name: rates["greedy"] for name, rates in plan.items()}),
        "cards": _gains(worth, "card"),
        "tokens": _gains(worth, "token"),
        "wishes": {
            count: [_short_wish(wish) for wish in by_kind if wish["taken"] >= WANTED]
            for count, by_kind in wishes.items()
        },
    }


def _short_wish(wish: Wish) -> dict[str, object]:
    kind = {name: wish[name] for name in ("level", "points", "cost")}
    return {**kind, "taken": round(wish["taken"], 2)}


def _all_rounded(rates: dict[str, WinRates]) -> dict[str, WinRates]:
    return {
        name: {count: _rounded(rate) for count, rate in by_count.items()}
        for name, by_count in rates.items()
    }


def _rounded(rates: dict[str, float]) -> dict[str, float]:
    return {name: round(rate, 4) for name, rate in rates.items()}


def _gains(worth: list[Gain], kind: str) -> dict[str, dict[str, float]]:
    """Growth of the chance to win by number of players and by card or token."""
    result: dict[str, dict[str, float]] = {}
    for case in worth:
        name, _, index = case["gift"].partition(" ")
        if name == kind and case["round"] == EARLY:
            by_index = result.setdefault(str(case["players"]), {})
            by_index[index] = round(case["gain"], 4)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=lab.DATA / "strategy")
    parser.add_argument("--report", type=Path, required=True)
    app = lab.REPOSITORY / "web/src/strategy.json"
    parser.add_argument("--app", type=Path, default=app)
    options = parser.parse_args()
    folder: Path = options.folder
    parts = {
        name: json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))
        for name in (
            "statistics",
            "habits",
            "trees",
            "strength",
            "worth",
            "plan",
            "starts",
        )
    }
    report: Path = options.report
    report.write_text(json.dumps(parts, indent=1) + "\n", encoding="utf-8")
    short = short_form(
        parts["habits"], parts["worth"], parts["starts"]["wishes"], parts["plan"]
    )
    target: Path = options.app
    target.write_text(json.dumps(short, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
