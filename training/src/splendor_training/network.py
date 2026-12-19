from dataclasses import dataclass
from pathlib import Path

import torch
from safetensors.torch import load_file, save_file
from torch import Tensor, nn
from torch.nn import functional

from splendor_training.records import ACTIONS, FEATURES, SEATS


@dataclass(frozen=True)
class Shape:
    hidden: int = 256
    depth: int = 1
    value_hidden: int = 64


class Network(nn.Module):
    """Scores moves and seats, like `crates/splendor-bots/src/network.rs`.

    The value scores become chances of winning after a softmax over the seats in play.
    """

    def __init__(self, shape: Shape) -> None:
        super().__init__()
        self.embedding = nn.EmbeddingBag(
            FEATURES + 1, shape.hidden, mode="sum", padding_idx=FEATURES
        )
        self.embedding_bias = nn.Parameter(torch.zeros(shape.hidden))
        self.residual = nn.ModuleList(
            nn.Linear(shape.hidden, shape.hidden) for _ in range(shape.depth)
        )
        self.policy = nn.Linear(shape.hidden, ACTIONS)
        self.value_hidden = nn.Linear(shape.hidden, shape.value_hidden)
        self.value = nn.Linear(shape.value_hidden, SEATS)
        with torch.no_grad():
            self.embedding.weight.normal_(0.0, 0.05)
            self.embedding.weight[FEATURES] = 0.0
            self.policy.weight.mul_(0.1)
            self.value.weight.mul_(0.1)

    def forward(self, features: Tensor) -> tuple[Tensor, Tensor]:
        state = functional.relu(self.embedding(features) + self.embedding_bias)
        for layer in self.residual:
            state = state + functional.relu(layer(state))
        value_state = functional.relu(self.value_hidden(state))
        return self.policy(state), self.value(value_state)


def save(network: Network, path: Path) -> None:
    """Writes the weights without the padding row, which the Rust code does not need."""
    tensors = {name: t.detach().cpu() for name, t in network.state_dict().items()}
    tensors["embedding.weight"] = tensors["embedding.weight"][:FEATURES].clone()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    save_file(tensors, temporary)
    temporary.replace(path)


def load(path: Path) -> Network:
    tensors = load_file(path)
    depth = sum(name.startswith("residual.") for name in tensors) // 2
    embedding = tensors["embedding.weight"]
    shape = Shape(embedding.shape[1], depth, tensors["value_hidden.bias"].shape[0])
    network = Network(shape)
    padding = torch.zeros(1, shape.hidden)
    tensors["embedding.weight"] = torch.cat([embedding, padding])
    network.load_state_dict(tensors)
    return network


def log_policy(scores: Tensor, actions: Tensor) -> Tensor:
    """Log-probabilities of the listed moves; places without a move get a tiny value."""
    is_unused = actions == ACTIONS
    chosen = scores.gather(1, actions.masked_fill(is_unused, 0))
    return functional.log_softmax(chosen.masked_fill(is_unused, -1e9), dim=1)


def log_chances(scores: Tensor, players: Tensor) -> Tensor:
    seats = torch.arange(SEATS, device=scores.device)
    is_empty = seats >= players.unsqueeze(1)
    return functional.log_softmax(scores.masked_fill(is_empty, -1e9), dim=1)
