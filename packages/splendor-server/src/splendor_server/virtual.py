import secrets

from splendor_engine import Bot, Game

from splendor_server.schemas import GameState, Seat, SeatKind
from splendor_server.session import SEARCH_THREADS, GameSession, WrongTurnError

MCTS_MILLISECONDS = 1500


class VirtualGame(GameSession):
    """A game played entirely in the app, by people and bots."""

    def __init__(self, seats: list[Seat]) -> None:
        super().__init__(seats, Game(len(seats), secrets.randbits(64)))
        self._bots = [_create_bot(seat.kind) for seat in seats]

    def play_human(self, move: str, version: int) -> GameState:
        with self._lock:
            self._check_version(version)
            if self._game.is_over or self._current_bot() is not None:
                raise WrongTurnError
            return self._play(move)

    def play_bot(self, version: int) -> GameState:
        with self._lock:
            self._check_version(version)
            bot = self._current_bot()
            if self._game.is_over or bot is None:
                raise WrongTurnError
            return self._play(bot.rank(self._game)[0].move)

    def _play(self, move: str) -> GameState:
        if move not in self._game.legal_moves():
            raise ValueError("move is not legal in the current position")
        nobles = len(self._game.players[self._game.current_player].nobles)
        self._log_move(move, self._card_named_in(move))
        self._game.play(move)
        self._log_new_noble(nobles)
        self._version += 1
        return self._state()

    def _current_bot(self) -> Bot | None:
        return self._bots[self._game.current_player]

    def _legal_moves(self) -> list[str]:
        return [] if self._current_bot() else self._game.legal_moves()

    def _viewer(self) -> int | None:
        humans = [i for i, seat in enumerate(self._seats) if seat.kind == "human"]
        if len(humans) == 1:
            return humans[0]
        current = self._game.current_player
        return current if current in humans else None


def _create_bot(kind: SeatKind) -> Bot | None:
    seed = secrets.randbits(64)
    match kind:
        case "human":
            return None
        case "random":
            return Bot.random(seed)
        case "greedy":
            return Bot.greedy(seed)
        case "mcts":
            return Bot.mcts(MCTS_MILLISECONDS, SEARCH_THREADS, seed)
