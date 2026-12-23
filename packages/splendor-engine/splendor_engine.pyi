"""Splendor rules engine.

Gem counts are ordered diamond, sapphire, emerald, ruby, onyx.
Token counts add gold last. Cards and nobles are indices into `CARDS` and `NOBLES`.

Moves are strings listed in `MOVES`, for example "take DSE", "take DD", "reserve 2/0",
"reserve 2/deck", "buy 1/3", "buy hand/0", "return G", "noble 1" and "pass".
Invalid input raises `ValueError`.
"""

from os import PathLike
from typing import Literal, final

type _Phase = Literal[
    "action", "reveal", "return_tokens", "choose_noble", "finished", "stalemate"
]

# Tokens, owned cards, covered cards as (tier, bonus, points), reserved cards as
# (tier, card, hidden) and nobles.
type _PlayerPosition = tuple[
    list[int],
    list[int],
    list[tuple[int, int, int]],
    list[tuple[int, int | None, bool]],
    list[int],
]
type _EffectKind = Literal[
    "finishes", "points", "noble", "noble_progress", "unlocks", "denies"
]
type _PlanStep = Literal["win", "block", "buy", "reserve", "collect"]

CARDS: tuple[Card, ...]
NOBLES: tuple[Noble, ...]
MOVES: tuple[str, ...]

@final
class Card:
    @property
    def tier(self) -> int: ...
    @property
    def bonus(self) -> int: ...
    @property
    def points(self) -> int: ...
    @property
    def cost(self) -> list[int]: ...

@final
class Noble:
    @property
    def points(self) -> int: ...
    @property
    def requirement(self) -> list[int]: ...

@final
class Reserved:
    @property
    def tier(self) -> int: ...
    @property
    def card(self) -> int | None:
        """`None` when the card is unknown."""
    @property
    def hidden(self) -> bool:
        """Whether the card was drawn from a deck, unseen by opponents."""

@final
class Player:
    @property
    def tokens(self) -> list[int]: ...
    @property
    def bonuses(self) -> list[int]: ...
    @property
    def points(self) -> int: ...
    @property
    def cards(self) -> list[int]: ...
    @property
    def covered(self) -> list[tuple[int, int, int]]:
        """Tier, bonus and points of bought cards whose cost is not known."""
    @property
    def reserved(self) -> list[Reserved]: ...
    @property
    def nobles(self) -> list[int]: ...

@final
class Game:
    def __new__(cls, players: int, seed: int) -> Game: ...
    @staticmethod
    def from_position(
        players: list[_PlayerPosition],
        table: list[list[int | None]],
        nobles: list[int],
        current_player: int,
        round: int,
        seed: int,
    ) -> Game:
        """Continue a physical game from the start of a turn.

        `table` lists tiers 1 to 3 and `nobles` those that have not visited anyone.
        An impossible position raises `ValueError` with the name of the problem.
        """
    @property
    def bank(self) -> list[int]: ...
    @property
    def table(self) -> list[list[int | None]]: ...
    @property
    def deck_sizes(self) -> list[int]: ...
    @property
    def nobles(self) -> list[int | None]: ...
    @property
    def players(self) -> list[Player]: ...
    @property
    def current_player(self) -> int: ...
    @property
    def round(self) -> int: ...
    @property
    def phase(self) -> _Phase: ...
    @property
    def is_over(self) -> bool: ...
    def legal_moves(self) -> list[str]: ...
    def play(self, move: str) -> None:
        """Play a move and draw the card it uncovers, if any, at random."""
    def record(self, move: str, payment: list[int] | None = None) -> None:
        """Play a move from a physical game; the uncovered card is given to `reveal`."""
    def possible_reveals(self) -> list[int]: ...
    def reveal(self, card: int | None) -> None:
        """Reveal the drawn card; `None` keeps a blind reservation unknown."""
    def possible_purchases(self, index: int) -> list[int]:
        """Cards that an unknown reserved card could be, if it is bought now."""
    def identify_reserved(self, player: int, index: int, card: int) -> None: ...
    def view(self, observer: int) -> Game:
        """The position without opponents' blind reservations."""
    def determinize(self) -> None:
        """Replace unknown cards with random possible ones."""
    def copy(self) -> Game: ...
    def rewards(self) -> list[float] | None: ...

@final
class RankedMove:
    @property
    def move(self) -> str: ...
    @property
    def win_chance(self) -> float | None:
        """Estimated probability of winning, for bots that can tell."""

@final
class Network:
    """A model shared by any number of bots.

    An unreadable or outdated file raises `ValueError`, also for `Trees`.
    """

    def __new__(cls, path: str | PathLike[str]) -> Network: ...

@final
class Trees:
    """A model shared by any number of bots."""

    def __new__(cls, path: str | PathLike[str]) -> Trees: ...

@final
class Stop:
    """Ends a search early, from another thread. Its result should then be dropped."""

    def __new__(cls) -> Stop: ...
    def request(self) -> None: ...
    @property
    def is_requested(self) -> bool: ...

@final
class Bot:
    """Bots see only what the current player would see at the table."""

    @staticmethod
    def random(seed: int) -> Bot: ...
    @staticmethod
    def greedy(seed: int) -> Bot: ...
    @staticmethod
    def evolved(seed: int) -> Bot:
        """The greedy bot with weights found by evolution."""
    @staticmethod
    def mcts(iterations: int, seed: int, stop: Stop | None = None) -> Bot:
        """The same seed and iterations always give the same moves, also in `search`."""
    @staticmethod
    def trees(model: Trees, seed: int) -> Bot:
        """Looks one move ahead with boosted trees."""
    @staticmethod
    def policy(model: Network, seed: int) -> Bot:
        """Plays the first choice of a network, without search."""
    @staticmethod
    def search(
        model: Network, iterations: int, seed: int, stop: Stop | None = None
    ) -> Bot:
        """Tree search guided by a network."""
    def rank(self, game: Game) -> list[RankedMove]:
        """Legal moves from best to worst; empty when nobody is to move."""

@final
class Effect:
    """A fact about what a move changes. Only fields that fit the kind are set."""

    @property
    def kind(self) -> _EffectKind: ...
    @property
    def amount(self) -> int | None:
        """Points gained, or cards still missing for a noble."""
    @property
    def card(self) -> int | None: ...
    @property
    def noble(self) -> int | None: ...
    @property
    def seat(self) -> int | None: ...

def effects(game: Game, move: str) -> list[Effect]:
    """What a legal move of the current player changes."""

@final
class CardWorth:
    """What a card is worth to one player, and how far away it is."""

    @property
    def card(self) -> int: ...
    @property
    def value(self) -> float: ...
    @property
    def price(self) -> int:
        """Tokens to pay."""
    @property
    def turns(self) -> int:
        """Turns of collecting before the player can buy the card."""
    @property
    def cards(self) -> int:
        """Cards within reach that still need its color."""
    @property
    def nobles(self) -> int:
        """Nobles that still need its color."""

@final
class Plan:
    """What the simple plan from the strategy guide says about a position."""

    @property
    def step(self) -> _PlanStep | None:
        """`None` when it is not the player's turn or the plan has no answer."""
    @property
    def move(self) -> str | None: ...
    @property
    def wanted(self) -> list[int]:
        """The card to collect for, and the next one."""
    @property
    def cards(self) -> list[CardWorth]:
        """Cards on the table and those reserved by the player."""

def plan(game: Game, player: int) -> Plan: ...
