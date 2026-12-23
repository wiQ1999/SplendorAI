"""The queue must never work for people who no longer wait."""

import asyncio
from collections.abc import Callable
from pathlib import Path
from threading import Event
from time import monotonic, sleep

import pytest
from fastapi.testclient import TestClient
from splendor_engine import Stop
from splendor_server import app as server
from splendor_server import tasks
from splendor_server.app import create_app
from splendor_server.schemas import GameState, Hints, TaskResult, Ticket
from splendor_server.settings import Iterations, QueueSettings, Settings
from splendor_server.tasks import TaskGoneError, TaskQueue

ENDLESS = 2**32 - 1


@pytest.fixture(autouse=True)
def hurry(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tasks, "PATIENCE", 0.05)


def result(version: int) -> TaskResult:
    return Hints(version=version, hints=[])


def ask(queue: TaskQueue, ticket: str) -> Ticket:
    return asyncio.run(queue.follow(ticket))


def wait_until(is_true: Callable[[], bool]) -> None:
    deadline = monotonic() + 5
    while not is_true():
        assert monotonic() < deadline, "nothing happened for 5 seconds"
        sleep(0.01)


def is_gone(queue: TaskQueue, ticket: str) -> bool:
    try:
        ask(queue, ticket)
    except TaskGoneError:
        return True
    return False


class Blocker:
    """A task that lasts until it is told to end or is stopped."""

    def __init__(self) -> None:
        self.may_end = Event()
        self.was_stopped = Event()
        self.started = Event()

    def __call__(self, stop: Stop) -> TaskResult:
        self.started.set()
        while not self.may_end.wait(0.01):
            if stop.is_requested:
                self.was_stopped.set()
                raise TaskGoneError
        return result(0)


def busy_queue(abandoned_after: float = 60) -> tuple[TaskQueue, Blocker, str]:
    queue, blocker = TaskQueue(1, abandoned_after), Blocker()
    ticket = queue.submit(blocker, name="blocker", group="blocker")
    assert blocker.started.wait(5)
    return queue, blocker, ticket


def test_tasks_wait_in_order_and_know_their_place() -> None:
    queue, blocker, first = busy_queue()
    done: list[int] = []

    def work(number: int) -> Callable[[Stop], TaskResult]:
        def run(_: Stop) -> TaskResult:
            done.append(number)
            return result(number)

        return run

    waiting = [queue.submit(work(i), name="task") for i in range(3)]
    assert ask(queue, first).place is None
    assert [ask(queue, ticket).place for ticket in waiting] == [1, 2, 3]

    queue.release(waiting[0])
    assert is_gone(queue, waiting[0])
    assert [ask(queue, ticket).place for ticket in waiting[1:]] == [1, 2]

    blocker.may_end.set()
    wait_until(lambda: ask(queue, waiting[2]).result is not None)
    assert ask(queue, waiting[2]).result == result(2)
    assert done == [1, 2]


def test_workers_compute_at_once() -> None:
    queue, blockers = TaskQueue(3, 60), [Blocker() for _ in range(4)]
    for blocker in blockers:
        queue.submit(blocker, name="blocker")
    assert all(blocker.started.wait(5) for blocker in blockers[:3])
    assert not blockers[3].started.wait(0.1)
    blockers[1].may_end.set()
    assert blockers[3].started.wait(5)
    for blocker in blockers:
        blocker.may_end.set()


def test_shared_task_lives_as_long_as_one_person_waits() -> None:
    queue, blocker, first = busy_queue()
    work = Blocker()
    tickets = [queue.submit(work, name="shared", key="same") for _ in range(2)]
    assert [ask(queue, ticket).place for ticket in tickets] == [1, 1]
    queue.release(tickets[0])
    assert ask(queue, tickets[1]).place == 1
    queue.release(tickets[1])
    blocker.may_end.set()
    wait_until(lambda: ask(queue, first).result is not None)
    assert not work.started.wait(0.1)


def test_abandoned_tasks_are_dropped() -> None:
    queue, blocker, first = busy_queue(abandoned_after=0.4)
    work = Blocker()
    abandoned = queue.submit(work, name="abandoned")
    end = monotonic() + 0.8
    while monotonic() < end:
        assert ask(queue, first).result is None
    assert is_gone(queue, abandoned)
    assert not blocker.was_stopped.is_set()

    assert blocker.was_stopped.wait(5), "nobody asks about the running task either"
    assert not work.started.is_set()


def test_worker_is_free_again_after_a_cancelled_task() -> None:
    queue, blocker, first = busy_queue()
    other = queue.submit(lambda _: result(7), name="other", group="other")
    queue.cancel_group("blocker")
    assert is_gone(queue, first)
    assert blocker.was_stopped.wait(5)
    wait_until(lambda: ask(queue, other).result == result(7))


@pytest.mark.parametrize("error", [ValueError("photo_format"), KeyboardInterrupt()])
def test_failure_reaches_the_person_and_not_the_next_task(error: BaseException) -> None:
    queue = TaskQueue(1, 60)

    def fail(_: Stop) -> TaskResult:
        raise error

    ticket = queue.submit(fail, name="failure")
    with pytest.raises((ValueError, RuntimeError)):
        wait_until(lambda: ask(queue, ticket).result is not None)
    other = queue.submit(lambda _: result(1), name="other")
    wait_until(lambda: ask(queue, other).result == result(1))


def endless_app(folder: Path) -> TestClient:
    settings = Settings(
        queue=QueueSettings(workers=1),
        iterations=Iterations(hints=ENDLESS, alphazero=ENDLESS, mcts=ENDLESS),
    )
    return TestClient(create_app(folder, settings))


def new_game(client: TestClient, *kinds: str) -> GameState:
    seats = [{"name": "A", "kind": kind} for kind in kinds]
    response = client.post("/api/games", json={"seats": seats})
    return GameState.model_validate(response.json())


def order(client: TestClient, state: GameState, path: str) -> Ticket:
    url = f"/api/games/{state.id}/{path}"
    response = client.post(url, json={"version": state.version})
    assert response.status_code == 200, response.text
    return Ticket.model_validate(response.json())


def test_move_does_not_wait_for_a_hint_and_cancels_it(tmp_path: Path) -> None:
    client = endless_app(tmp_path)
    state = new_game(client, "human", "greedy")
    ticket = order(client, state, "hints")
    assert (ticket.place, ticket.result) == (None, None)
    other = order(client, new_game(client, "human", "human"), "hints")
    assert other.place == 1

    url = f"/api/games/{state.id}/moves"
    illegal = {"version": 0, "move": "buy 9/9"}
    assert client.post(url, json=illegal).status_code == 422
    assert client.get(f"/api/tasks/{ticket.id}").status_code == 200

    started = monotonic()
    move = {"version": 0, "move": state.legal_moves[0]}
    assert client.post(url, json=move).status_code == 200
    assert monotonic() - started < 1
    assert client.get(f"/api/tasks/{ticket.id}").status_code == 410

    def is_next_running() -> bool:
        return client.get(f"/api/tasks/{other.id}").json()["place"] is None

    wait_until(is_next_running)
    assert client.delete(f"/api/tasks/{other.id}").status_code == 204
    assert client.get(f"/api/tasks/{other.id}").status_code == 410


def test_every_change_of_a_real_table_cancels_the_hint(tmp_path: Path) -> None:
    client = endless_app(tmp_path)
    player = {"tokens": [0] * 6, "cards": [], "reserved": [], "nobles": []}
    position = {
        "players": [player, player],
        "table": [[0, 1, 2, 3], [40, 41, 42, 43], [70, 71, 72, 73]],
        "nobles": [0, 1, 2],
        "current_player": 0,
        "round": 0,
    }
    body = {"names": ["Me", "Ann"], "advised": 0, "position": position}
    state = GameState.model_validate(client.post("/api/tables", json=body).json())
    changes: list[tuple[str, str, dict[str, object]]] = [
        ("PUT", "position", {"position": position}),
        ("POST", "undo", {}),
        ("POST", "moves", {"move": "take DSE"}),
    ]
    for method, path, change in changes:
        ticket = order(client, state, "hints")
        body = {"version": state.version, **change}
        response = client.request(method, f"/api/games/{state.id}/{path}", json=body)
        state = GameState.model_validate(response.json())
        assert client.get(f"/api/tasks/{ticket.id}").status_code == 410, path


def test_forgotten_game_leaves_no_task(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(server, "MAX_GAMES", 1)
    client = endless_app(tmp_path)
    ticket = order(client, new_game(client, "mcts", "human"), "bot-moves")
    assert ticket.result is None
    new_game(client, "human", "human")
    assert client.get(f"/api/tasks/{ticket.id}").status_code == 410


def test_stopped_bot_does_not_move_and_can_be_asked_again(tmp_path: Path) -> None:
    client = endless_app(tmp_path)
    state = new_game(client, "mcts", "human")
    first, second = (order(client, state, "bot-moves") for _ in range(2))
    for ticket in (first, second):
        client.delete(f"/api/tasks/{ticket.id}")
    again = order(client, state, "bot-moves")
    assert client.get(f"/api/games/{state.id}").json()["version"] == 0
    assert client.get(f"/api/tasks/{again.id}").status_code == 200
    client.delete(f"/api/tasks/{again.id}")
