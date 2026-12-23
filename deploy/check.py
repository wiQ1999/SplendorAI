"""Checks a running app from outside and measures how fast it answers.

python deploy/check.py http://localhost:8000

Needs only Python. Creates a few games, which count towards the limit of new games.
"""

import argparse
import json
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from pathlib import Path
from statistics import median
from typing import TypedDict
from urllib.parse import urlsplit

SEARCHES = ["mcts", "alphazero_quick", "alphazero", "alphazero_deep"]
BOTS = [
    *["random", "greedy", "evolved", "trees", "imitation", "ppo"],
    *["alphazero_instinct", *SEARCHES],
]


class Game(TypedDict):
    id: str
    version: int
    is_over: bool
    current_player: int


class Reading(TypedDict):
    parts: list[object]


class Failure(Exception):
    pass


class App:
    """One connection, kept open as a browser does."""

    def __init__(self, url: str) -> None:
        self.url = url
        parts = urlsplit(url)
        secure = parts.scheme == "https"
        self._connection = (HTTPSConnection if secure else HTTPConnection)(
            parts.netloc, timeout=60
        )

    def send(self, method: str, path: str, body: bytes | None = None) -> bytes:
        headers = {"Content-Type": "application/json"}
        try:
            self._connection.request(method, path, body, headers)
            response = self._connection.getresponse()
            data = response.read()
        except (OSError, HTTPException) as error:
            raise Failure(f"{method} {self.url}{path}: {error}") from error
        if response.status == 429:
            wait = response.headers["Retry-After"]
            raise Failure(f"too many new games, try again in {wait} s")
        if response.status >= 400:
            raise Failure(f"{method} {path}: status {response.status}")
        return data

    def new_game(self, kinds: list[str]) -> Game:
        seats = [{"name": f"Seat {i}", "kind": kind} for i, kind in enumerate(kinds, 1)]
        body = json.dumps({"seats": seats}).encode()
        return json.loads(self.send("POST", "/api/games", body))

    def compute[T](self, _: type[T], path: str, body: bytes) -> tuple[T, float]:
        """The result of a task, and the seconds it took with waiting in the queue."""
        start = time.monotonic()
        ticket = json.loads(self.send("POST", path, body))
        while ticket["result"] is None:
            ticket = json.loads(self.send("GET", f"/api/tasks/{ticket['id']}"))
        return ticket["result"], time.monotonic() - start

    def ask(self, game: Game, what: str) -> tuple[Game, float]:
        body = json.dumps({"version": game["version"]}).encode()
        return self.compute(Game, f"/api/games/{game['id']}/{what}", body)


def check_files(app: App) -> None:
    if b"<html" not in app.send("GET", "/"):
        raise Failure("the web app is not built")
    catalog = json.loads(app.send("GET", "/api/catalog"))
    missing = [bot for bot in BOTS if bot not in catalog["bots"]]
    if missing:
        raise Failure(f"models are missing for: {', '.join(missing)}")
    if not catalog["reads_photos"]:
        raise Failure("the networks that read photos are missing")
    print("ok  the web app, every bot and photo reading are present")


def measure(app: App, rounds: int) -> None:
    times: defaultdict[str, list[float]] = defaultdict(list)
    game = app.new_game(SEARCHES)
    for _ in range(rounds * len(SEARCHES)):
        kind = SEARCHES[game["current_player"]]
        game, seconds = app.ask(game, "bot-moves")
        times[kind].append(seconds)
    # The server remembers the hints of a position, so asking again measures nothing.
    times["hints"] = [app.ask(app.new_game(["human", "random"]), "hints")[1]]
    for name, seconds in times.items():
        print(f"ok  {name:16} {_summary(seconds)}")


def check_photo(app: App, photo: Path) -> None:
    reading, seconds = app.compute(Reading, "/api/photos", photo.read_bytes())
    found = len(reading["parts"])
    print(f"ok  photo            {seconds:5.2f} s, {found} things recognised")


def play_together(url: str, people: int, seconds: float) -> None:
    end = time.monotonic() + seconds

    def play(_: int) -> list[float]:
        app = App(url)
        game = app.new_game(["alphazero", "alphazero"])
        times: list[float] = []
        while not game["is_over"] and time.monotonic() < end:
            game, taken = app.ask(game, "bot-moves")
            times.append(taken)
        return times

    with ThreadPoolExecutor(people) as pool:
        times = [taken for result in pool.map(play, range(people)) for taken in result]
    print(f"ok  {people} games at once   {_summary(times)}, {len(times)} moves")


def _summary(times: list[float]) -> str:
    return f"usually {median(times):5.2f} s, at most {max(times):5.2f} s"


def main() -> None:
    parser = argparse.ArgumentParser(description="Check a running Splendor AI")
    parser.add_argument("url", help="for example http://localhost:8000")
    parser.add_argument("--photo", type=Path, help="a photo of a table to read")
    parser.add_argument("--rounds", type=int, default=5)
    parser.add_argument("--games", type=int, default=4, help="games at once")
    args = parser.parse_args()
    app = App(args.url)
    try:
        check_files(app)
        measure(app, args.rounds)
        if args.photo:
            check_photo(app, args.photo)
        play_together(args.url, args.games, seconds=20)
    except Failure as failure:
        sys.exit(f"FAILED  {failure}")


if __name__ == "__main__":
    main()
