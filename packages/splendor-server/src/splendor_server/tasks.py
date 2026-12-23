"""One queue for everything that takes long to compute.

The browser holds a ticket and keeps asking about it. A task lives only as long as
somebody asks, so the queue never works for people who have left.
"""

import asyncio
import logging
import secrets
from collections.abc import Callable, Hashable
from concurrent.futures import Future
from dataclasses import dataclass, field
from threading import Condition, Lock, Thread
from time import monotonic

from splendor_engine import Stop

from splendor_server.schemas import TaskResult, Ticket

logger = logging.getLogger(__name__)

PATIENCE = 1.0
"""Seconds for which an answer is delayed in the hope of a result."""

type Work = Callable[[Stop], TaskResult]


class TaskGoneError(Exception):
    """The task was cancelled or nobody has asked about it for too long."""


@dataclass(eq=False)
class _Task:
    name: str
    group: str | None = None
    key: Hashable = None
    work: Work | None = None
    stop: Stop = field(default_factory=Stop)
    added: float = field(default_factory=monotonic)
    finished: Future[None] = field(default_factory=Future[None])
    """Also set when the task is cancelled, to wake up those who wait."""
    result: TaskResult | None = None
    error: BaseException | None = None


@dataclass
class _Holder:
    task: _Task
    deadline: float


class TaskQueue:
    """Runs tasks in the order in which they came, a few at once."""

    def __init__(self, workers: int, abandoned_after: float) -> None:
        self._most_workers = workers
        self._abandoned_after = abandoned_after
        self._lock = Lock()
        self._task_added = Condition(self._lock)
        self._ticket_added = Condition(self._lock)
        self._waiting: list[_Task] = []
        self._running: list[_Task] = []
        self._holders: dict[str, _Holder] = {}
        self._workers = 0
        self._idle = 0
        self._is_watched = False

    def submit(
        self,
        work: Work,
        *,
        name: str,
        group: str | None = None,
        key: Hashable = None,
    ) -> str:
        """Returns a ticket. Tasks with the same key are computed once.

        `work` runs in another thread. Its result is dropped once `Stop` is requested.
        """
        with self._lock:
            task = self._find(key)
            if task is None:
                task = _Task(name, group, key, work)
                self._waiting.append(task)
                self._call_worker()
            return self._give_ticket(task)

    def answer(self, result: TaskResult) -> str:
        """A ticket for something that is already known."""
        task = _Task("known", result=result)
        task.finished.set_result(None)
        with self._lock:
            return self._give_ticket(task)

    async def follow(self, ticket: str) -> Ticket:
        """Waits a moment for the result, then tells how things are.

        Raises what the task raised, or `TaskGoneError`.
        """
        finished = self._renew(ticket).finished
        if not finished.done():
            await asyncio.wait({asyncio.wrap_future(finished)}, timeout=PATIENCE)
        task = self._renew(ticket)
        if task.error is not None:
            raise task.error
        with self._lock:
            waits = task in self._waiting
            place = self._waiting.index(task) + 1 if waits else None
        return Ticket(id=ticket, place=place, result=task.result)

    def release(self, ticket: str) -> None:
        """The holder no longer needs the result."""
        with self._lock:
            self._take_ticket(ticket)

    def cancel_group(self, group: str) -> None:
        with self._lock:
            for task in [*self._waiting, *self._running]:
                if task.group == group:
                    self._cancel(task)

    def _find(self, key: Hashable) -> _Task | None:
        for task in [*self._running, *self._waiting]:
            if key is not None and task.key == key and not task.stop.is_requested:
                return task
        return None

    def _give_ticket(self, task: _Task) -> str:
        ticket = secrets.token_urlsafe(12)
        self._holders[ticket] = _Holder(task, monotonic() + self._abandoned_after)
        if not self._is_watched:
            self._is_watched = True
            Thread(target=self._watch, name="abandoned-tasks", daemon=True).start()
        self._ticket_added.notify()
        return ticket

    def _renew(self, ticket: str) -> _Task:
        with self._lock:
            holder = self._holders.get(ticket)
            if holder is None:
                raise TaskGoneError
            holder.deadline = monotonic() + self._abandoned_after
            return holder.task

    def _take_ticket(self, ticket: str) -> None:
        holder = self._holders.pop(ticket, None)
        if holder is None:
            return
        task = holder.task
        is_needed = any(other.task is task for other in self._holders.values())
        if not is_needed and not task.finished.done():
            self._cancel(task)

    def _cancel(self, task: _Task) -> None:
        task.stop.request()
        if task in self._waiting:
            self._waiting.remove(task)
            logger.info("%s: cancelled in the queue", task.name)
        for ticket in [t for t, h in self._holders.items() if h.task is task]:
            del self._holders[ticket]
        if not task.finished.done():
            task.finished.set_result(None)

    def _call_worker(self) -> None:
        if self._idle < len(self._waiting) and self._workers < self._most_workers:
            self._workers += 1
            name = f"worker-{self._workers}"
            Thread(target=self._work, name=name, daemon=True).start()
        self._task_added.notify()

    def _work(self) -> None:
        while True:
            with self._lock:
                while not self._waiting:
                    self._idle += 1
                    self._task_added.wait()
                    self._idle -= 1
                task = self._waiting.pop(0)
                self._running.append(task)
            self._compute(task)
            with self._lock:
                self._running.remove(task)
                if not task.finished.done():
                    task.finished.set_result(None)
            del task  # An idle worker must not keep the last result in memory.

    def _compute(self, task: _Task) -> None:
        started = monotonic()
        assert task.work is not None
        try:
            task.result = task.work(task.stop)
        except Exception as error:
            task.error = error
        except BaseException as error:  # A panic in Rust must not end the worker.
            logger.exception("%s failed", task.name)
            task.error = RuntimeError(str(error))
        task.work = None
        logger.info(
            "%s: waited %.2f s, %s after %.2f s",
            task.name,
            started - task.added,
            "stopped" if task.stop.is_requested else "finished",
            monotonic() - started,
        )

    def _watch(self) -> None:
        """Drops tickets that nobody has asked about for too long."""
        with self._lock:
            while True:
                now = monotonic()
                for ticket in [
                    t for t, h in self._holders.items() if h.deadline <= now
                ]:
                    self._take_ticket(ticket)
                deadlines = [holder.deadline for holder in self._holders.values()]
                self._ticket_added.wait(min(deadlines) - now if deadlines else None)
