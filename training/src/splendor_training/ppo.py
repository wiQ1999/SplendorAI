"""Proximal policy optimization: learns from its own games, without a teacher."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import torch
from torch.optim import Optimizer

from splendor_training import lab, records
from splendor_training.network import (
    Network,
    Shape,
    load,
    log_chances,
    log_policy,
    save,
)
from splendor_training.records import Samples
from splendor_training.run import DEVICE, Report, Run
from splendor_training.supervised import field


@dataclass(frozen=True)
class Settings:
    iterations: int = 600
    games: int = 6_000
    """Games per iteration, split equally between 2, 3 and 4 players."""
    epochs: int = 3
    batch_size: int = 8192
    learning_rate: float = 5e-4
    final_learning_rate: float = 5e-5
    clip: float = 0.2
    entropy_bonus: float = 0.01
    final_entropy_bonus: float = 0.001
    value_weight: float = 0.5
    snapshot_every: int = 20
    """Iterations between the earlier networks kept as opponents."""
    opponents: int = 8
    evaluate_every: int = 25


def train(
    settings: Settings, start: Path | None, shape: Shape, folder: Path, result: Path
) -> None:
    run = Run(folder)
    done = run.last_iteration()
    if done is None:
        save(load(start) if start else Network(shape), run.network_path(0))
        done = 0
    network = run.open_network(done)
    optimizer = torch.optim.Adam(network.parameters(), eps=1e-5, fused=True)
    run.restore(done, optimizer)

    for iteration in range(done + 1, settings.iterations + 1):
        samples = _play(run, settings, iteration)
        progress = iteration / settings.iterations
        learning_rate = _decay(
            settings.learning_rate, settings.final_learning_rate, progress
        )
        for group in optimizer.param_groups:
            group["lr"] = learning_rate
        bonus = _decay(settings.entropy_bonus, settings.final_entropy_bonus, progress)
        rng = np.random.default_rng(iteration)
        report = _improve(network, optimizer, samples, settings, bonus, rng)
        report["samples"] = len(samples)
        run.save(iteration, network, optimizer)
        previous = iteration - 1
        if previous % settings.snapshot_every != 0:
            run.network_path(previous).unlink(missing_ok=True)
        if iteration % settings.evaluate_every == 0:
            latest = f"policy,{run.network_path(iteration)}"
            for players in (2, 3, 4):
                rate = lab.win_rate(latest, "evolved", players, 300, seed=7)
                report[f"wins_{players}p"] = rate
            save(network, result)
        run.report(iteration, report)
    save(network, result)


def _decay(first: float, last: float, progress: float) -> float:
    return first * (last / first) ** progress


def _play(run: Run, settings: Settings, iteration: int) -> Samples:
    path = run.samples_path(0)
    newest = iteration - 1
    snapshots = range(0, newest, settings.snapshot_every)
    earlier = [run.network_path(i) for i in snapshots][-settings.opponents :]
    pool = ["--opponents", ",".join(map(str, earlier))] if earlier else []
    lab.run(
        "rollout", "--network", run.network_path(newest), *pool,
        "--games", settings.games, "--seed", iteration * 1_000_000, "--out", path,
    )  # fmt: skip
    return records.read(path, records.PLAYED)


def _improve(
    network: Network,
    optimizer: Optimizer,
    samples: Samples,
    settings: Settings,
    entropy_bonus: float,
    rng: np.random.Generator,
) -> Report:
    advantages = samples["advantage"]
    center, spread = float(advantages.mean()), float(advantages.std()) + 1e-8
    totals = torch.zeros(4, device=DEVICE)
    batches = len(samples) // settings.batch_size
    for _ in range(settings.epochs):
        order = rng.permutation(len(samples))
        for chosen in np.array_split(order, batches):
            batch = samples[np.sort(chosen)]
            scores, value_scores = network(field(batch, "features", torch.int32))
            policy = log_policy(scores, field(batch, "actions", torch.int64))
            move = field(batch, "chosen", torch.int64).unsqueeze(1)
            before = field(batch, "probability", torch.float32).clamp(min=1e-9).log()
            change = policy.gather(1, move).squeeze(1) - before
            ratio = change.exp()
            advantage = field(batch, "advantage", torch.float32)
            advantage = (advantage - center) / spread
            limited = ratio.clamp(1 - settings.clip, 1 + settings.clip)
            policy_loss = -torch.min(ratio * advantage, limited * advantage).mean()
            entropy = -(policy.exp() * policy).sum(dim=1).mean()
            chances = log_chances(value_scores, field(batch, "players", torch.int64))
            outcome = field(batch, "outcome", torch.float32)
            value_loss = -(outcome * chances).sum(dim=1).mean()

            loss = policy_loss + settings.value_weight * value_loss
            loss = loss - entropy_bonus * entropy
            optimizer.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(network.parameters(), 0.5)
            optimizer.step()
            divergence = (ratio - 1 - change).mean()
            parts = [policy_loss, value_loss, entropy, divergence]
            totals += torch.stack(parts).detach()
    names = ["policy_loss", "value_loss", "entropy", "divergence"]
    averages = (totals / (batches * settings.epochs)).tolist()
    return dict(zip(names, averages, strict=True))
