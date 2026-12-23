import secrets

from splendor_engine import Game, Stop

from splendor_server.bots import available_kinds, create_bot
from splendor_server.schemas import BotKind, GameState, Seat
from splendor_server.session import GameSession, Services, WrongTurnError, is_blind
from splendor_server.tasks import TaskGoneError


class VirtualGame(GameSession):
    """A game played entirely in the app, by people and bots."""

    def __init__(self, seats: list[Seat], services: Services) -> None:
        kinds = [seat.kind for seat in seats if seat.kind != "human"]
        if not set(kinds) <= set(available_kinds()):
            raise ValueError("the model of a bot is missing")
        super().__init__(seats, Game(len(seats), secrets.randbits(64)), services)

    def play_human(self, move: str, version: int) -> GameState:
        with self._lock:
            self._check_version(version)
            if self._game.is_over or self._current_bot() is not None:
                raise WrongTurnError
            state = self._play(move)
            self.cancel_tasks()
            return state

    def request_bot_move(self, version: int) -> str:
        """A ticket for the position after the move of the bot."""
        with self._lock:
            self._check_version(version)
            kind = self._current_bot()
            if self._game.is_over or kind is None:
                raise WrongTurnError
            position, seed = self._game.copy(), self._seed_for("move")

            def think(stop: Stop) -> GameState:
                bot = create_bot(kind, seed, self._iterations, stop)
                return self._play_bot(bot.rank(position)[0].move, version, stop)

            return self._submit(think, kind)

    def _play_bot(self, move: str, version: int, stop: Stop) -> GameState:
        with self._lock:
            if stop.is_requested:
                raise TaskGoneError
            self._check_version(version)
            return self._play(move)

    def _play(self, move: str) -> GameState:
        if move not in self._game.legal_moves():
            raise ValueError("move is not legal in the current position")
        nobles = len(self._game.players[self._game.current_player].nobles)
        self._log_move(move, self._card_named_in(move))
        self._game.play(move)
        self._log_new_noble(nobles)
        if is_blind(move):
            self._log_drawn_card()
        self._version += 1
        return self._state()

    def _current_bot(self) -> BotKind | None:
        kind = self._seats[self._game.current_player].kind
        return None if kind == "human" else kind

    def _legal_moves(self) -> list[str]:
        return [] if self._current_bot() else self._game.legal_moves()

    def _viewer(self) -> int | None:
        humans = [i for i, seat in enumerate(self._seats) if seat.kind == "human"]
        if len(humans) == 1:
            return humans[0]
        current = self._game.current_player
        return current if current in humans else None
