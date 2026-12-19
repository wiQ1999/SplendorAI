"""Samples written by `crates/splendor-lab/src/record.rs`."""

from pathlib import Path

import numpy as np
from numpy.typing import NDArray

# Layout of `crates/splendor-bots/src/encoding.rs`.
FEATURES = 2749
ACTIONS = 230
SEATS = 4
MAX_ACTIVE = 192
MAX_LEGAL = 48

type Samples = NDArray[np.void]

_POSITION = [("features", "<u2", MAX_ACTIVE), ("actions", "u1", MAX_LEGAL)]

SEARCHED = np.dtype(
    [
        *_POSITION,
        ("policy", "<u2", MAX_LEGAL),
        ("outcome", "<f4", SEATS),
        ("chances", "<f4", SEATS),
        ("is_full", "u1"),
        ("players", "u1"),
    ]
)
"""Positions searched by `lab self-play`; seats are counted from the player to move."""

PLAYED = np.dtype(
    [
        *_POSITION,
        ("outcome", "<f4", SEATS),
        ("probability", "<f4"),
        ("advantage", "<f4"),
        ("chosen", "u1"),
        ("players", "u1"),
    ]
)
"""Moves drawn from a network by `lab rollout`."""


def read(path: Path, layout: np.dtype[np.void]) -> Samples:
    return np.fromfile(path, dtype=layout)
