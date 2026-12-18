"""Splendor rules engine.

Gem counts are ordered diamond, sapphire, emerald, ruby, onyx.
Token counts add gold last. Cards and nobles are indices into `CARDS` and `NOBLES`.

Moves are strings listed in `MOVES`, for example "take DSE", "take DD", "reserve 2/0",
"reserve 2/deck", "buy 1/3", "buy hand/0", "return G", "noble 1" and "pass".
Invalid input raises `ValueError`.
"""

from typing import Literal, final

type _Phase = Literal[
    "action", "reveal", "return_tokens", "choose_noble", "finished", "stalemate"
]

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
    def reserved(self) -> list[Reserved]: ...
    @property
    def nobles(self) -> list[int]: ...

@final
class Game:
    def __new__(cls, players: int, seed: int) -> Game: ...
    @staticmethod
    def from_setup(
        players: int, table: list[list[int]], nobles: list[int], seed: int
    ) -> Game:
        """Start from the cards (tiers 1 to 3) and nobles on a physical table."""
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
    def identify_reserved(self, player: int, index: int, card: int) -> None: ...
    def view(self, observer: int) -> Game:
        """The position without opponents' blind reservations."""
    def determinize(self) -> None:
        """Replace unknown reserved cards with random possible ones."""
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
class Bot:
    """Bots see only what the current player would see at the table."""

    @staticmethod
    def random(seed: int) -> Bot: ...
    @staticmethod
    def greedy(seed: int) -> Bot: ...
    @staticmethod
    def mcts(milliseconds: int, threads: int, seed: int) -> Bot: ...
    def rank(self, game: Game) -> list[RankedMove]:
        """Legal moves from best to worst; empty when nobody is to move."""
