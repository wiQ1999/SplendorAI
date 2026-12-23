from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

type BotKind = Literal[
    "random",
    "greedy",
    "evolved",
    "trees",
    "imitation",
    "ppo",
    "mcts",
    "alphazero_instinct",
    "alphazero_quick",
    "alphazero",
    "alphazero_deep",
]
type SeatKind = Literal["human"] | BotKind
type Phase = Literal[
    "action", "reveal", "return_tokens", "choose_noble", "finished", "stalemate"
]
type SeatName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)
]


type TokenCount = Annotated[int, Field(ge=0, le=10)]
type TableRow = Annotated[list[int | None], Field(min_length=4, max_length=4)]
type PartKind = Literal["card", "covered", "back", "noble", "token"]
type Corners = Annotated[list[tuple[float, float]], Field(min_length=4, max_length=4)]
"""Clockwise from the top left corner of the thing itself."""
type EffectKind = Literal[
    "finishes", "points", "noble", "noble_progress", "unlocks", "denies"
]
type PlanStep = Literal["win", "block", "buy", "reserve", "collect"]


class Seat(BaseModel):
    name: SeatName
    kind: SeatKind


class NewGame(BaseModel):
    seats: Annotated[list[Seat], Field(min_length=2, max_length=4)]


class Request(BaseModel):
    """Refers to one version of a position, so that outdated requests are noticed."""

    version: int


class MoveRequest(Request):
    move: str
    card: int | None = None
    """Identity of a reserved card that was unknown until it was bought."""


class RevealRequest(Request):
    card: int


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
    bots: list[BotKind]
    """Bots that can be chosen, because their models are present."""
    reads_photos: bool
    """Whether the networks that read photos are present."""


class CoveredCard(BaseModel):
    """A bought card of which only the top can be seen, so its cost is unknown."""

    tier: int
    bonus: int
    points: int


class ReservedCard(BaseModel):
    tier: int
    card: int | None
    hidden: bool = False
    """Drawn from a deck, so opponents have not seen it."""


class PlayerPosition(BaseModel):
    tokens: Annotated[list[TokenCount], Field(min_length=6, max_length=6)]
    cards: list[int]
    covered: list[CoveredCard] = []
    reserved: list[ReservedCard]
    nobles: list[int]


class Position(BaseModel):
    """A physical table at the start of a turn."""

    players: list[PlayerPosition]
    table: Annotated[list[TableRow], Field(min_length=3, max_length=3)]
    nobles: list[int]
    current_player: Annotated[int, Field(ge=0)]
    round: Annotated[int, Field(ge=0, lt=1000)]


class NewTable(BaseModel):
    names: Annotated[list[SeatName], Field(min_length=2, max_length=4)]
    advised: Annotated[int, Field(ge=0)]
    """Seat of the person who uses the app and receives hints."""
    position: Position


class PhotoPart(BaseModel):
    """Something recognised in a photo."""

    kind: PartKind
    id: int
    """Card, tier of a back, noble or color of tokens.

    For a covered card it is any card with the same tier, bonus and points."""
    count: int
    """Tokens in the stack."""
    counts: list[float]
    """How likely a stack has 1, 2 and more tokens."""
    certainty: Annotated[float, Field(ge=0, le=1)]
    corners: Corners
    """In pixels of the photo."""


class PhotoReading(BaseModel):
    width: int
    height: int
    parts: list[PhotoPart]


class MapRequest(BaseModel):
    photos: Annotated[list[PhotoReading], Field(min_length=1, max_length=12)]
    """Photos of the same table, read one by one."""
    players: Annotated[int, Field(ge=2, le=4)]


class MapPart(BaseModel):
    """Something on the table, put together from all photos that show it."""

    kind: PartKind
    id: int
    count: int
    certainty: float
    corners: Corners
    """In millimetres, on a map seen from above."""
    owner: int | None
    """The player who has it, in the order of turns, or nobody."""
    slot: tuple[int, int] | None
    """Row and column of a card on the shared table, from the lowest tier."""
    places: list[Corners | None]
    """Where it is in each photo, if it was found there."""


class TableMap(BaseModel):
    width: float
    height: float
    parts: list[MapPart]


class PositionRequest(Request):
    position: Position


class PlayerState(BaseModel):
    name: str
    kind: SeatKind
    tokens: list[int]
    bonuses: list[int]
    points: int
    cards: list[int]
    covered: list[CoveredCard]
    reserved: list[ReservedCard]
    nobles: list[int]


class LogEntry(BaseModel):
    round: int
    seat: int
    move: str
    card: int | None
    noble: int | None


class MoveEffect(BaseModel):
    kind: EffectKind
    amount: int | None
    card: int | None
    noble: int | None
    seat: int | None


class Hint(BaseModel):
    move: str
    card: int | None
    win_chance: float | None
    effects: list[MoveEffect]


class Hints(BaseModel):
    version: int
    hints: list[Hint]


type TaskResult = GameState | Hints | PhotoReading


class Ticket(BaseModel):
    """Stands for a task in the queue, until the browser has its result."""

    id: str
    place: int | None
    """1 for the next task to start; nothing when it is being computed or ready."""
    result: TaskResult | None


class CardWorth(BaseModel):
    """What a card is worth to the viewer, by the rules of the strategy guide."""

    card: int
    value: float
    price: int
    """Tokens to pay."""
    turns: int
    """Turns of collecting before the viewer can buy it."""
    cards: int
    """Cards within reach that still need its color."""
    nobles: int
    """Nobles that still need its color."""


class PlannedMove(BaseModel):
    step: PlanStep
    move: str
    card: int | None


class Plan(BaseModel):
    """What the simple plan from the strategy guide tells the viewer."""

    next: PlannedMove | None
    """Present only on the viewer's turn."""
    wanted: list[int]
    """The card to collect for, and the next one."""
    cards: list[CardWorth]


class GameState(BaseModel):
    id: str
    physical: bool
    """Whether the game is played on a real table and only recorded here."""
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
    can_undo: bool
    reveal_options: list[int]
    """Cards that could be the one waiting to be revealed."""
    purchase_options: list[list[int]]
    """For each reserved card of the current player: what it could be, if unknown."""
    plan: Plan | None
    """Present while the game lasts and somebody is the viewer."""
