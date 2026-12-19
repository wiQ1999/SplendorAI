"""Improves a network with games of a search that the network itself guides."""

import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import torch

from splendor_training import lab, records
from splendor_training.network import Network, Shape, load, save
from splendor_training.run import Run
from splendor_training.supervised import fit


@dataclass(frozen=True)
class Settings:
    iterations: int = 100
    games: int = 3_000
    """Games per iteration, split equally between 2, 3 and 4 players."""
    full: int = 200
    quick: int = 50
    window: int = 20
    """Iterations whose games are still used for training."""
    reuse: float = 4.0
    """How many times an average position is used."""
    batch_size: int = 4096
    learning_rate: float = 1e-3
    final_learning_rate: float = 1e-4
    outcome_share: float = 0.5
    evaluate_every: int = 10


def train(
    settings: Settings, start: Path | None, shape: Shape, folder: Path, result: Path
) -> None:
    run = Run(folder)
    done = run.last_iteration()
    if done is None:
        first = load(start) if start else Network(shape)
        save(first, run.network_path(0))
        done = 0
    network = run.open_network(done)
    optimizer = torch.optim.AdamW(network.parameters(), weight_decay=1e-4, fused=True)
    run.restore(done, optimizer)

    lab.finish(_start_games(run, settings, done))
    for iteration in range(done + 1, settings.iterations + 1):
        # The next games start before training ends, so they use the previous network.
        games = _start_games(run, settings, iteration)
        first = max(0, iteration - settings.window)
        paths = [run.samples_path(i) for i in range(first, iteration)]
        recent = [records.read(p, records.SEARCHED) for p in paths if p.exists()]
        samples = np.concatenate(recent)
        progress = iteration / settings.iterations
        ratio = settings.final_learning_rate / settings.learning_rate
        for group in optimizer.param_groups:
            group["lr"] = settings.learning_rate * ratio**progress
        steps = int(len(recent[-1]) * settings.reuse / settings.batch_size)
        report = fit(
            network, optimizer, samples, max(steps, 1), settings.batch_size,
            settings.outcome_share, np.random.default_rng(iteration),
        )  # fmt: skip
        report["samples"] = len(samples)
        lab.finish(games)
        run.save(iteration, network, optimizer)
        if first > 0:
            run.samples_path(first - 1).unlink(missing_ok=True)
        if iteration % settings.evaluate_every == 0:
            latest = f"policy,{run.network_path(iteration)}"
            reference = f"policy,{run.network_path(0)}"
            for players in (2, 3, 4):
                rate = lab.win_rate(latest, reference, players, 500, seed=7)
                report[f"wins_{players}p"] = rate
        run.report(iteration, report)
        save(network, result)


def _start_games(run: Run, settings: Settings, iteration: int) -> subprocess.Popen[str]:
    newest = run.last_iteration() or 0
    return lab.start(
        "self-play", "--evaluator", run.network_path(newest),
        "--games", settings.games, "--full", settings.full, "--quick", settings.quick,
        "--seed", (iteration + 1) * 1_000_000, "--out", run.samples_path(iteration),
    )  # fmt: skip
