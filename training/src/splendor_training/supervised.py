"""Training on positions judged by a search. Shared by imitation and AlphaZero."""

from dataclasses import dataclass

import numpy as np
import torch
from torch import Tensor
from torch.optim import Optimizer

from splendor_training.network import Network, log_chances, log_policy
from splendor_training.records import Samples
from splendor_training.run import DEVICE, Report


@dataclass(frozen=True)
class Losses:
    policy: Tensor
    value: Tensor


def field(samples: Samples, name: str, kind: torch.dtype) -> Tensor:
    values = np.ascontiguousarray(samples[name])
    return torch.from_numpy(values).to(DEVICE, non_blocking=True).to(kind)


def losses(network: Network, batch: Samples, outcome_share: float) -> Losses:
    """`outcome_share` balances the final result against the estimate of the search."""
    scores, value_scores = network(field(batch, "features", torch.int32))
    policy = log_policy(scores, field(batch, "actions", torch.int64))
    target = field(batch, "policy", torch.float32)
    is_full = field(batch, "is_full", torch.float32)
    target = target / target.sum(dim=1, keepdim=True).clamp(min=1.0)
    # The entropy of the target is subtracted, so that a perfect copy scores zero.
    entropy = -(target * target.clamp(min=1e-9).log()).sum(dim=1)
    policy_loss = -(target * policy).sum(dim=1) - entropy

    chances = log_chances(value_scores, field(batch, "players", torch.int64))
    outcome = field(batch, "outcome", torch.float32)
    expected = field(batch, "chances", torch.float32)
    value_target = outcome_share * outcome + (1 - outcome_share) * expected
    value_loss = -(value_target * chances).sum(dim=1)
    full_count = is_full.sum().clamp(min=1.0)
    return Losses((policy_loss * is_full).sum() / full_count, value_loss.mean())


def fit(
    network: Network,
    optimizer: Optimizer,
    samples: Samples,
    steps: int,
    batch_size: int,
    outcome_share: float,
    rng: np.random.Generator,
) -> Report:
    network.train()
    policy_sum = torch.zeros((), device=DEVICE)
    value_sum = torch.zeros((), device=DEVICE)
    for _ in range(steps):
        chosen = np.sort(rng.integers(0, len(samples), batch_size))
        loss = losses(network, samples[chosen], outcome_share)
        optimizer.zero_grad()
        (loss.policy + loss.value).backward()
        torch.nn.utils.clip_grad_norm_(network.parameters(), 1.0)
        optimizer.step()
        policy_sum += loss.policy.detach()
        value_sum += loss.value.detach()
    return {
        "policy_loss": policy_sum.item() / steps,
        "value_loss": value_sum.item() / steps,
    }
