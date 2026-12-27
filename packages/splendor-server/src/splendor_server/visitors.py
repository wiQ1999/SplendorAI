"""Keeps one visitor from filling the memory of the server with games."""

from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from ipaddress import IPv4Address, IPv6Address, ip_address, ip_network
from math import ceil
from threading import Lock
from time import monotonic

from fastapi import Request

VISITOR_HEADER = "CF-Connecting-IP"
"""Set by Cloudflare, which replaces whatever a visitor sends under this name."""


class TooManyGamesError(Exception):
    def __init__(self, seconds: int) -> None:
        super().__init__("too_many_games")
        self.seconds = seconds
        """After this time the visitor may create a game again."""


class GameLimit:
    """Allows a number of new games within any period of the given length."""

    def __init__(self, games: int, seconds: float) -> None:
        self._games = games
        self._seconds = seconds
        self._lock = Lock()
        self._created: dict[str, deque[float]] = {}

    @contextmanager
    def new_game(self, visitor: str | None) -> Iterator[None]:
        """Counts a game, unless creating it fails. Nobody limits an unnamed visitor."""
        if visitor is None:
            yield
            return
        now = monotonic()
        self._count(visitor, now)
        try:
            yield
        except BaseException:
            self._forget(visitor, now)
            raise

    def _count(self, visitor: str, now: float) -> None:
        with self._lock:
            self._drop_old(now)
            created = self._created.setdefault(visitor, deque())
            if len(created) >= self._games:
                raise TooManyGamesError(ceil(created[0] + self._seconds - now))
            created.append(now)

    def _forget(self, visitor: str, time: float) -> None:
        with self._lock:
            created = self._created.get(visitor)
            if created is not None and time in created:
                created.remove(time)

    def _drop_old(self, now: float) -> None:
        for visitor, created in list(self._created.items()):
            while created and created[0] <= now - self._seconds:
                created.popleft()
            if not created:
                del self._created[visitor]


def visitor_of(request: Request, tunnel: IPv4Address | IPv6Address) -> str | None:
    """The address of a visitor, or nothing for a person at this computer.

    Cloudflare Tunnel names the visitor in a header. It is believed only from the
    tunnel and this computer, because anybody else could write it too.
    """
    address = request.client.host if request.client else ""
    local = _is_this_computer(address)
    named = request.headers.get(VISITOR_HEADER)
    if named is not None and (local or address == str(tunnel)):
        return _shared_part(named)
    return None if local else _shared_part(address)


def _is_this_computer(address: str) -> bool:
    try:
        return ip_address(address).is_loopback
    except ValueError:
        return False


def _shared_part(address: str) -> str:
    """One home usually has a whole /64 network of IPv6 addresses."""
    try:
        parsed = ip_address(address)
    except ValueError:
        return "unknown"
    if isinstance(parsed, IPv6Address):
        if parsed.ipv4_mapped:
            return str(parsed.ipv4_mapped)
        return str(ip_network((parsed.packed, 64), strict=False))
    return str(parsed)
