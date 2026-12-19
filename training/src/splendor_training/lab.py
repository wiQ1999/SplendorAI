"""Runs the Rust program that plays the games."""

import json
import os
import subprocess
from collections.abc import Sequence
from pathlib import Path

REPOSITORY = Path(__file__).parents[3]
DATA = Path(os.environ.get("SPLENDOR_DATA", REPOSITORY / "training" / "data"))
_DEFAULT_LAB = REPOSITORY / "target" / "release" / "lab"


def start(command: str, *arguments: object) -> subprocess.Popen[str]:
    """Starts the lab in the background; `finish` waits for it."""
    lab = os.environ.get("SPLENDOR_LAB", str(_DEFAULT_LAB))
    text = [str(argument) for argument in arguments]
    return subprocess.Popen([lab, command, *text], stdout=subprocess.PIPE, text=True)


def finish(process: subprocess.Popen[str]) -> str:
    output, _ = process.communicate()
    if process.returncode != 0:
        raise RuntimeError(f"the lab failed with code {process.returncode}")
    return output.strip()


def run(command: str, *arguments: object) -> str:
    return finish(start(command, *arguments))


def win_rate(bot: str, opponent: str, players: int, deals: int, seed: int) -> float:
    """Share of wins of `bot` at tables where `opponent` takes the other seats."""
    result = DATA / f"evaluation-{os.getpid()}.json"
    bots: Sequence[str] = ["bot=" + bot]
    bots += [f"opponent{i}={opponent}" for i in range(1, players)]
    named = [part for entry in bots for part in ("--bot", entry)]
    options = ["--players", players, "--deals", deals, "--seed", seed]
    run(
        "tournament", *named, *options, "--anchor", "bot", "--threads", 12,
        "--out", result,
    )  # fmt: skip
    report = json.loads(result.read_text())
    result.unlink()
    return float(report["bots"][0]["win_rate"])
