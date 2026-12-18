from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

type SeatKind = Literal["human", "random", "greedy", "mcts"]
type Phase = Literal[
    "action", "reveal", "return_tokens", "choose_noble", "finished", "stalemate"
]
type SeatName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)
]


class Seat(BaseModel):
    name: SeatName
    kind: SeatKind


class NewGame(BaseModel):
    seats: Annotated[list[Seat], Field(min_length=2, max_length=4)]


class BotTurn(BaseModel):
    version: int


class HumanMove(BaseModel):
    version: int
    move: str


class CardInfo(BaseModel):
    tier: int
    bonus: int
    points: int
    cost: list[int]


class NobleInfo(BaseModel):
    points: int
    requirement: list[int]


class Catalog(BaseModel):
    cards: list[CardInfo]
    nobles: list[NobleInfo]


class ReservedCard(BaseModel):
    tier: int
    card: int | None


class PlayerState(BaseModel):
    name: str
    kind: SeatKind
    tokens: list[int]
    bonuses: list[int]
    points: int
    cards: list[int]
    reserved: list[ReservedCard]
    nobles: list[int]


class LogEntry(BaseModel):
    round: int
    seat: int
    move: str
    card: int | None
    noble: int | None


class GameState(BaseModel):
    id: str
    version: int
    phase: Phase
    round: int
    current_player: int
    is_over: bool
    viewer: int | None
    """Seat whose blind reservations are shown."""
    bank: list[int]
    table: list[list[int | None]]
    deck_sizes: list[int]
    nobles: list[int | None]
    players: list[PlayerState]
    legal_moves: list[str]
    """Empty when a bot is to move."""
    log: list[LogEntry]
    rewards: list[float] | None
