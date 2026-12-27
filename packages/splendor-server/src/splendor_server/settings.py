"""Settings that differ between devices, read from `splendor.toml`."""

import os
import tomllib
from ipaddress import IPv4Address
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, Field, IPvAnyAddress, ValidationError

SETTINGS_FILE = Path(__file__).parents[4] / "splendor.toml"

type Count = Annotated[int, Field(ge=1, lt=2**32)]


class QueueSettings(BaseModel, extra="forbid", frozen=True):
    workers: Count | Literal["auto"] = "auto"
    abandoned_after: Annotated[float, Field(ge=5)] = 15
    """Seconds without a question from the browser."""

    @property
    def worker_count(self) -> int:
        if self.workers == "auto":
            return max(1, (os.process_cpu_count() or 2) - 1)
        return self.workers


class Iterations(BaseModel, extra="forbid", frozen=True):
    """How many times a search looks ahead before it answers."""

    mcts: Count = 20_000
    alphazero_quick: Count = 4_000
    alphazero: Count = 16_000
    alphazero_deep: Count = 64_000
    hints: Count = 16_000


class GameLimits(BaseModel, extra="forbid", frozen=True):
    """How many games one visitor may create within a period of time."""

    new_games: Count = 10
    minutes: Annotated[float, Field(gt=0)] = 10
    tunnel: IPvAnyAddress = IPv4Address("127.0.0.1")
    """Cloudflare Tunnel, trusted to name the visitors who come through it."""


class Settings(BaseModel, extra="forbid", frozen=True):
    queue: QueueSettings = QueueSettings()
    iterations: Iterations = Iterations()
    limits: GameLimits = GameLimits()


class SettingsError(Exception):
    """The message says what to correct."""


def load_settings(path: Path = SETTINGS_FILE) -> Settings:
    """A missing file or setting means the default value."""
    if not path.is_file():
        return Settings()
    try:
        return Settings.model_validate(tomllib.loads(path.read_text("utf-8")))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise SettingsError(f"{path.name}: {error}") from error
    except ValidationError as error:
        problems = [
            f"{path.name}: {_name(problem['loc'])}: {problem['msg']}"
            for problem in error.errors()
        ]
        raise SettingsError("\n".join(problems)) from error


def _name(place: tuple[int | str, ...]) -> str:
    """The section and the setting, without the variants of its type."""
    return ".".join(str(part) for part in place[:2])
