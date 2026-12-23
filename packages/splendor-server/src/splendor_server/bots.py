"""Creates the bots that people can choose in the app."""

from functools import cache
from pathlib import Path

from splendor_engine import Bot, Network, Stop, Trees

from splendor_server.schemas import BotKind
from splendor_server.settings import Iterations

MODELS = Path(__file__).parents[4] / "models"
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


def create_bot(
    kind: BotKind, seed: int, iterations: Iterations, stop: Stop | None = None
) -> Bot:
    """Raises `ValueError` if the model of the bot is missing."""
    match kind:
        case "random":
            return Bot.random(seed)
        case "greedy":
            return Bot.greedy(seed)
        case "evolved":
            return Bot.evolved(seed)
        case "mcts":
            return Bot.mcts(iterations.mcts, seed, stop)
        case "trees":
            return Bot.trees(_trees(MODELS / "trees.safetensors"), seed)
        case "imitation" | "ppo":
            return Bot.policy(_network(MODELS / f"{kind}.safetensors"), seed)
        case "alphazero_instinct":
            return Bot.policy(_alphazero(), seed)
        case "alphazero_quick":
            return Bot.search(_alphazero(), iterations.alphazero_quick, seed, stop)
        case "alphazero":
            return Bot.search(_alphazero(), iterations.alphazero, seed, stop)
        case "alphazero_deep":
            return Bot.search(_alphazero(), iterations.alphazero_deep, seed, stop)


def create_adviser(seed: int, iterations: Iterations, stop: Stop) -> Bot:
    """The strongest available bot."""
    if "alphazero" in available_kinds():
        return Bot.search(_alphazero(), iterations.hints, seed, stop)
    return Bot.mcts(iterations.hints, seed, stop)


@cache
def available_kinds() -> list[BotKind]:
    """Bots whose models are present, from the weakest to the strongest."""
    return [kind for kind in ALL_KINDS if _is_available(kind)]


def _is_available(kind: BotKind) -> bool:
    try:
        create_bot(kind, 0, Iterations())
    except ValueError:
        return False
    return True


def _alphazero() -> Network:
    return _network(MODELS / "alphazero.safetensors")


@cache
def _network(path: Path) -> Network:
    return Network(path)


@cache
def _trees(path: Path) -> Trees:
    return Trees(path)
