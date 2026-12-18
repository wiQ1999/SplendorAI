import os
import secrets
from threading import Lock

from splendor_engine import Bot, Game

from splendor_server.schemas import (
    GameState,
    LogEntry,
    PlayerState,
    ReservedCard,
    Seat,
    SeatKind,
)

MCTS_MILLISECONDS = 1500
NOBODY = 4


class StaleVersionError(Exception):
    """The position changed since the client last saw it."""


class WrongTurnError(Exception):
    """A bot was asked to play for a human, or the other way round."""


class GameSession:
    def __init__(self, seats: list[Seat]) -> None:
        self.id = secrets.token_urlsafe(8)
        self._seats = seats
        self._game = Game(len(seats), secrets.randbits(64))
        self._bots = [_create_bot(seat.kind) for seat in seats]
        self._log: list[LogEntry] = []
        self._lock = Lock()

    def state(self) -> GameState:
        with self._lock:
            return self._state()

    def play_human(self, move: str, version: int) -> GameState:
        with self._lock:
            self._check_version(version)
            if self._game.is_over or self._current_bot() is not None:
                raise WrongTurnError
            self._play(move)
            return self._state()

    def play_bot(self, version: int) -> GameState:
        with self._lock:
            self._check_version(version)
            bot = self._current_bot()
            if self._game.is_over or bot is None:
                raise WrongTurnError
            self._play(bot.rank(self._game)[0].move)
            return self._state()

    def _check_version(self, version: int) -> None:
        if version != len(self._log):
            raise StaleVersionError

    def _current_bot(self) -> Bot | None:
        return self._bots[self._game.current_player]

    def _play(self, move: str) -> None:
        if move not in self._game.legal_moves():
            raise ValueError("move is not legal in the current position")
        seat = self._game.current_player
        card = self._card_taken_by(move)
        game_round = self._game.round
        nobles_before = self._game.players[seat].nobles
        self._game.play(move)
        nobles = self._game.players[seat].nobles
        noble = nobles[-1] if len(nobles) > len(nobles_before) else None
        entry = LogEntry(round=game_round, seat=seat, move=move, card=card, noble=noble)
        self._log.append(entry)

    def _card_taken_by(self, move: str) -> int | None:
        """The card named by a move, unless opponents cannot see it."""
        match move.replace("/", " ").split():
            case ["buy", "hand", index]:
                player = self._game.players[self._game.current_player]
                return player.reserved[int(index)].card
            case ["buy" | "reserve", tier, slot] if slot != "deck":
                return self._game.table[int(tier) - 1][int(slot)]
            case _:
                return None

    def _viewer(self) -> int | None:
        humans = [i for i, seat in enumerate(self._seats) if seat.kind == "human"]
        if len(humans) == 1:
            return humans[0]
        current = self._game.current_player
        return current if current in humans else None

    def _state(self) -> GameState:
        viewer = self._viewer()
        view = self._game.view(NOBODY if viewer is None else viewer)
        players = [
            PlayerState(
                name=seat.name,
                kind=seat.kind,
                tokens=player.tokens,
                bonuses=player.bonuses,
                points=player.points,
                cards=player.cards,
                reserved=[
                    ReservedCard(tier=reserved.tier, card=reserved.card)
                    for reserved in player.reserved
                ],
                nobles=player.nobles,
            )
            for seat, player in zip(self._seats, view.players, strict=True)
        ]
        return GameState(
            id=self.id,
            version=len(self._log),
            phase=view.phase,
            round=view.round,
            current_player=view.current_player,
            is_over=view.is_over,
            viewer=viewer,
            bank=view.bank,
            table=view.table,
            deck_sizes=view.deck_sizes,
            nobles=view.nobles,
            players=players,
            legal_moves=[] if self._current_bot() else self._game.legal_moves(),
            log=self._log,
            rewards=view.rewards(),
        )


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
            threads = max(1, (os.cpu_count() or 2) // 2)
            return Bot.mcts(MCTS_MILLISECONDS, threads, seed)
