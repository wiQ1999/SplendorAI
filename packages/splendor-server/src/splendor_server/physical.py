import secrets
from collections.abc import Iterator
from contextlib import contextmanager

from splendor_engine import Game

from splendor_server.schemas import GameState, LogEntry, NewTable, Position, Seat
from splendor_server.session import GameSession, Services, WrongTurnError, is_blind

CORRECTION = "correct"


class PhysicalGame(GameSession):
    """A record of a game played on a real table. Every change can be undone."""

    def __init__(self, table: NewTable, services: Services) -> None:
        if len(table.names) != len(table.position.players):
            raise ValueError("player_count")
        if table.advised >= len(table.names):
            raise ValueError("player_count")
        seats = [Seat(name=name, kind="human") for name in table.names]
        super().__init__(seats, _create_game(table.position), services)
        self._advised = table.advised
        self._past: list[tuple[Game, list[LogEntry], int]] = []
        self._nobles_before = 0

    def play(self, move: str, card: int | None, version: int) -> GameState:
        """Records a move. `card` identifies a reserved card unknown until now."""
        with self._change(version):
            seat = self._game.current_player
            if card is not None:
                self._game.identify_reserved(seat, _hand_index(move), card)
            if move not in self._game.legal_moves():
                raise ValueError("move is not legal in the current position")
            self._nobles_before = len(self._game.players[seat].nobles)
            self._log_move(move, self._card_named_in(move))
            self._game.record(move)
            if is_blind(move) and seat != self._advised:
                self._game.reveal(None)
            self._log_new_noble(self._nobles_before)
        return self.state()

    def reveal(self, card: int, version: int) -> GameState:
        with self._change(version):
            self._game.reveal(card)
            if is_blind(self._log[-1].move):
                self._log_drawn_card()
            self._log_new_noble(self._nobles_before)
        return self.state()

    def correct(self, position: Position, version: int) -> GameState:
        """Replaces the position, e.g. after a mistake noticed too late to undo."""
        with self._change(version):
            if len(position.players) != len(self._seats):
                raise ValueError("player_count")
            self._game = _create_game(position)
            self._log_move(CORRECTION, None)
        return self.state()

    def undo(self, version: int) -> GameState:
        with self._lock:
            self._check_version(version)
            if not self._past:
                raise WrongTurnError
            self._game, self._log, self._nobles_before = self._past.pop()
            self._version += 1
            self.cancel_tasks()
            return self._state()

    @contextmanager
    def _change(self, version: int) -> Iterator[None]:
        """Remembers the position for `undo` and restores it if the change fails."""
        with self._lock:
            self._check_version(version)
            before = (self._game.copy(), self._log.copy(), self._nobles_before)
            try:
                yield
            except ValueError:
                self._game, self._log, self._nobles_before = before
                raise
            self._past.append(before)
            self._version += 1
            self.cancel_tasks()

    def _viewer(self) -> int:
        return self._advised

    def _legal_moves(self) -> list[str]:
        return self._game.legal_moves()

    def _state(self) -> GameState:
        hand = self._game.players[self._game.current_player].reserved
        return (
            super()
            ._state()
            .model_copy(
                update={
                    "physical": True,
                    "can_undo": bool(self._past),
                    "reveal_options": self._game.possible_reveals(),
                    "purchase_options": [
                        self._game.possible_purchases(index)
                        for index in range(len(hand))
                    ],
                }
            )
        )


def _hand_index(move: str) -> int:
    place, _, index = move.partition("/")
    if place != "buy hand" or not index.isdecimal():
        raise ValueError("only a reserved card can be identified")
    return int(index)


def _create_game(position: Position) -> Game:
    players = [
        (
            player.tokens,
            player.cards,
            [(card.tier, card.bonus, card.points) for card in player.covered],
            [(card.tier, card.card, card.hidden) for card in player.reserved],
            player.nobles,
        )
        for player in position.players
    ]
    return Game.from_position(
        players,
        position.table,
        position.nobles,
        position.current_player,
        position.round,
        secrets.randbits(64),
    )
