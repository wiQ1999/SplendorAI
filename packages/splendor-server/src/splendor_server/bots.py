"""Creates the bots that people can choose in the app."""

import os
import secrets
from functools import cache
from pathlib import Path

from splendor_engine import Bot

from splendor_server.schemas import BotKind

MODELS = Path(__file__).parents[4] / "models"
HINT_MILLISECONDS = 2000
# How long the bots that search may think about a move.
MOVE_MILLISECONDS: dict[BotKind, int] = {
    "mcts": 1500,
    "alphazero_quick": 100,
    "alphazero": 1500,
    "alphazero_deep": 5000,
}
SEARCH_THREADS = max(1, (os.cpu_count() or 2) // 2)
# From the weakest to the strongest, see docs/results.
ALL_KINDS: list[BotKind] = [
    "random",
    "greedy",
    "evolved",
    "imitation",
    "trees",
    "mcts",
    "ppo",
    "alphazero_instinct",
    "alphazero_quick",
    "alphazero",
    "alphazero_deep",
]


def create_bot(kind: BotKind, milliseconds: int | None = None) -> Bot:
    """Raises `ValueError` if the model of the bot is missing."""
    seed = secrets.randbits(64)
    milliseconds = milliseconds or MOVE_MILLISECONDS.get(kind, 0)
    match kind:
        case "random":
            return Bot.random(seed)
        case "greedy":
            return Bot.greedy(seed)
        case "evolved":
            return Bot.evolved(seed)
        case "mcts":
            return Bot.mcts(milliseconds, SEARCH_THREADS, seed)
        case "trees":
            return Bot.trees(_model(kind), seed)
        case "imitation" | "ppo":
            return Bot.policy(_model(kind), seed)
        case "alphazero_instinct":
            return Bot.policy(_model("alphazero"), seed)
        case "alphazero_quick" | "alphazero" | "alphazero_deep":
            return Bot.search(_model("alphazero"), milliseconds, SEARCH_THREADS, seed)


@cache
def available_kinds() -> list[BotKind]:
    """Bots whose models are present, from the weakest to the strongest."""
    return [kind for kind in ALL_KINDS if _is_available(kind)]


def create_adviser() -> Bot:
    """The strongest available bot."""
    is_trained = "alphazero" in available_kinds()
    return create_bot("alphazero" if is_trained else "mcts", HINT_MILLISECONDS)


def _is_available(kind: BotKind) -> bool:
    try:
        create_bot(kind)
    except ValueError:
        return False
    return True


def _model(kind: BotKind) -> Path:
    return MODELS / f"{kind}.safetensors"
