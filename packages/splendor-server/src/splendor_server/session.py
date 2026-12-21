import secrets
from abc import ABC, abstractmethod
from threading import Lock

from splendor_engine import Game, effects, plan

from splendor_server.bots import create_adviser
from splendor_server.schemas import (
    CardWorth,
    CoveredCard,
    GameState,
    Hint,
    Hints,
    LogEntry,
    MoveEffect,
    Plan,
    PlannedMove,
    PlayerState,
    ReservedCard,
    Seat,
)

HINT_COUNT = 3
NOBODY = 4


def is_blind(move: str) -> bool:
    return move.startswith("reserve") and move.endswith("/deck")


class StaleVersionError(Exception):
    """The position changed since the client last saw it."""


class WrongTurnError(Exception):
    """The request does not fit the player or the phase of the game."""


class GameSession(ABC):
    """A game with its history. Subclasses decide who may do what."""

    def __init__(self, seats: list[Seat], game: Game) -> None:
        self.id = secrets.token_urlsafe(8)
        self._seats = seats
        self._game = game
        self._log: list[LogEntry] = []
        self._version = 0
        self._lock = Lock()
        self._adviser = create_adviser()
        self._hints: Hints | None = None

    def state(self) -> GameState:
        with self._lock:
            return self._state()

    def hints(self, version: int) -> Hints:
        """The best moves of the person at the screen, found once for each position."""
        with self._lock:
            self._check_version(version)
            if self._hints is not None and self._hints.version == version:
                return self._hints
            if self._game.is_over or self._viewer() != self._game.current_player:
                raise WrongTurnError
            ranked = self._adviser.rank(self._game)[:HINT_COUNT]
            hints = [
                Hint(
                    move=entry.move,
                    card=self._card_named_in(entry.move),
                    win_chance=entry.win_chance,
                    effects=[
                        MoveEffect(
                            kind=effect.kind,
                            amount=effect.amount,
                            card=effect.card,
                            noble=effect.noble,
                            seat=effect.seat,
                        )
                        for effect in effects(self._game, entry.move)
                    ],
                )
                for entry in ranked
            ]
            self._hints = Hints(version=version, hints=hints)
            return self._hints

    @abstractmethod
    def _viewer(self) -> int | None:
        """Seat whose blind reservations may be shown."""

    @abstractmethod
    def _legal_moves(self) -> list[str]:
        """Moves that a person may make now."""

    def _check_version(self, version: int) -> None:
        if version != self._version:
            raise StaleVersionError

    def _log_move(self, move: str, card: int | None) -> None:
        """Must be called before the move is played."""
        seat = self._game.current_player
        entry = LogEntry(
            round=self._game.round, seat=seat, move=move, card=card, noble=None
        )
        self._log.append(entry)

    def _log_new_noble(self, nobles_before: int) -> None:
        entry = self._log[-1]
        nobles = self._game.players[entry.seat].nobles
        if len(nobles) > nobles_before:
            self._log[-1] = entry.model_copy(update={"noble": nobles[-1]})

    def _log_drawn_card(self) -> None:
        """Completes the entry of a card reserved from a deck, once it is known."""
        entry = self._log[-1]
        card = self._game.players[entry.seat].reserved[-1].card
        self._log[-1] = entry.model_copy(update={"card": card})

    def _visible_log(self, viewer: int | None) -> list[LogEntry]:
        return [
            entry.model_copy(update={"card": None})
            if is_blind(entry.move) and entry.seat != viewer
            else entry
            for entry in self._log
        ]

    def _card_named_in(self, move: str) -> int | None:
        """The card named by a legal move, unless opponents cannot see it."""
        match move.replace("/", " ").split():
            case ["buy", "hand", index]:
                player = self._game.players[self._game.current_player]
                return player.reserved[int(index)].card
            case ["buy" | "reserve", tier, slot] if slot != "deck":
                return self._game.table[int(tier) - 1][int(slot)]
            case _:
                return None

    def _plan(self, viewer: int) -> Plan:
        found = plan(self._game, viewer)
        step, move = found.step, found.move
        upcoming = None
        if step is not None and move is not None:
            card = self._card_named_in(move)
            upcoming = PlannedMove(step=step, move=move, card=card)
        return Plan(
            next=upcoming,
            wanted=found.wanted,
            cards=[
                CardWorth(
                    card=worth.card,
                    value=worth.value,
                    price=worth.price,
                    turns=worth.turns,
                    cards=worth.cards,
                    nobles=worth.nobles,
                )
                for worth in found.cards
            ],
        )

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
                covered=[
                    CoveredCard(tier=tier, bonus=bonus, points=points)
                    for tier, bonus, points in player.covered
                ],
                reserved=[
                    ReservedCard(
                        tier=reserved.tier, card=reserved.card, hidden=reserved.hidden
                    )
                    for reserved in player.reserved
                ],
                nobles=player.nobles,
            )
            for seat, player in zip(self._seats, view.players, strict=True)
        ]
        return GameState(
            id=self.id,
            physical=False,
            version=self._version,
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
            legal_moves=self._legal_moves(),
            log=self._visible_log(viewer),
            rewards=view.rewards(),
            can_undo=False,
            reveal_options=[],
            purchase_options=[],
            plan=None if viewer is None or view.is_over else self._plan(viewer),
        )
