"""Teaches a network to copy a search guided by the evolved heuristic."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import torch

from splendor_training import lab, records
from splendor_training.network import Network, Shape, save
from splendor_training.run import DEVICE, Run
from splendor_training.supervised import fit, losses


@dataclass(frozen=True)
class Settings:
    teacher: str = "evolved"
    games: int = 30_000
    iterations: int = 300
    """Search iterations of the teacher for every saved decision."""
    epochs: int = 12
    batch_size: int = 4096
    learning_rate: float = 2e-3
    outcome_share: float = 0.5


def train(settings: Settings, shape: Shape, folder: Path, result: Path) -> None:
    run = Run(folder)
    path = run.samples_path(0)
    if not path.exists():
        unfinished = path.with_suffix(".part")
        lab.run(
            "self-play", "--evaluator", settings.teacher, "--games", settings.games,
            "--full", settings.iterations, "--quick", settings.iterations // 4,
            "--full-share", 0.5, "--out", unfinished,
        )  # fmt: skip
        unfinished.replace(path)
    samples = records.read(path, records.SEARCHED)
    # Whole games are held out, because positions of one game resemble each other.
    held_out, samples = samples[: len(samples) // 50], samples[len(samples) // 50 :]

    network = Network(shape).to(DEVICE)
    optimizer = torch.optim.AdamW(network.parameters(), weight_decay=1e-4, fused=True)
    steps = len(samples) // settings.batch_size
    schedule = torch.optim.lr_scheduler.OneCycleLR(
        optimizer, settings.learning_rate, total_steps=settings.epochs
    )
    rng = np.random.default_rng(1)
    for epoch in range(1, settings.epochs + 1):
        report = fit(
            network, optimizer, samples, steps, settings.batch_size,
            settings.outcome_share, rng,
        )  # fmt: skip
        schedule.step()
        with torch.no_grad():
            check = losses(network, held_out[:100_000], settings.outcome_share)
        report["held_out_policy_loss"] = check.policy.item()
        report["held_out_value_loss"] = check.value.item()
        run.report(epoch, report)
        save(network, result)
