"""Trains the networks that read photos."""

import json
import time
from dataclasses import dataclass
from pathlib import Path

import torch
from splendor_photos.components import FACES, TALLEST_STACK
from splendor_photos.images import FACE_HEIGHT, FACE_WIDTH, STACK_SIZE
from torch import Tensor, nn
from torch.utils.data import DataLoader

from splendor_training.photos.components import Components
from splendor_training.photos.networks import (
    Detector,
    classifier,
    detector_loss,
    export,
)
from splendor_training.photos.samples import Samples

NETWORKS = ("detector", "reader", "counter")
_REPORT_EVERY = 250


@dataclass(frozen=True)
class Plan:
    steps: int
    batch_size: int
    learning_rate: float


PLANS = {
    "detector": Plan(14_000, 4, 4e-4),
    "reader": Plan(8_000, 48, 7e-4),
    "counter": Plan(5_000, 48, 7e-4),
}


def train(
    name: str,
    parts: Components,
    folder: Path,
    result: Path,
    start: Path | None = None,
    steps: int | None = None,
) -> None:
    """Resumes from the last checkpoint in `folder`, if there is one.

    Otherwise it begins with the networks of another run in the folder `start`.
    """
    plan = PLANS[name]
    steps = steps or plan.steps
    device = "cuda" if torch.cuda.is_available() else "cpu"
    network = _create(name).to(device)
    optimizer = torch.optim.AdamW(network.parameters(), plan.learning_rate)
    schedule = torch.optim.lr_scheduler.OneCycleLR(
        optimizer, plan.learning_rate, total_steps=steps, pct_start=0.1
    )
    folder.mkdir(parents=True, exist_ok=True)
    checkpoint = folder / f"{name}.pt"
    done = 0
    if checkpoint.exists():
        state = torch.load(checkpoint, map_location=device, weights_only=True)
        done = int(state["step"])
        for part, saved in (
            (network, "network"),
            (optimizer, "optimizer"),
            (schedule, "schedule"),
        ):
            part.load_state_dict(state[saved])
    elif start:
        state = torch.load(
            start / checkpoint.name, map_location=device, weights_only=True
        )
        _adopt(network, state["network"])

    loader = DataLoader(
        Samples(name, parts, seed=done + 1), plan.batch_size, num_workers=10,
        pin_memory=True, prefetch_factor=3,
    )  # fmt: skip
    batches = iter(loader)
    network.train()
    total, right, seen = 0.0, 0.0, 0
    started = time.monotonic()
    for step in range(done + 1, steps + 1):
        images, *targets = [t.to(device, non_blocking=True) for t in next(batches)]
        # Plain 32-bit numbers: on a GTX 1650 the 16-bit ones are slower and overflow.
        output = network(to_input(images))
        loss = _loss(output, targets)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(network.parameters(), 5.0)
        optimizer.step()
        schedule.step()

        total += loss.item()
        seen += 1
        if isinstance(output, Tensor):
            right += (output.argmax(1) == targets[0]).float().mean().item()
        if step % _REPORT_EVERY == 0 or step == steps:
            report = {
                "network": name, "step": step, "loss": round(total / seen, 4),
                "correct": round(right / seen, 4),
                "seconds": round(time.monotonic() - started),
            }  # fmt: skip
            print(json.dumps(report), flush=True)
            total, right, seen = 0.0, 0.0, 0
            parts_of_state = {
                "network": network.state_dict(),
                "optimizer": optimizer.state_dict(),
                "schedule": schedule.state_dict(),
            }
            torch.save({"step": step, **parts_of_state}, checkpoint)
    _export(name, network, result / f"{name}.onnx")


def _adopt(network: nn.Module, weights: dict[str, Tensor]) -> None:
    """Takes over all layers that still have the same size."""
    own = network.state_dict()
    fitting = {name: w for name, w in weights.items() if w.shape == own[name].shape}
    network.load_state_dict({**own, **fitting})


def to_input(images: Tensor) -> Tensor:
    """The same as `splendor_photos.images.normalize`, on the graphics card."""
    mean = torch.tensor([0.406, 0.456, 0.485], device=images.device) * 255
    deviation = torch.tensor([0.225, 0.224, 0.229], device=images.device) * 255
    scaled = (images.float() - mean) / deviation
    return scaled.movedim(-1, -3).contiguous()


def _create(name: str) -> nn.Module:
    if name == "detector":
        return Detector()
    return classifier(FACES if name == "reader" else TALLEST_STACK)


def _loss(output: Tensor | tuple[Tensor, Tensor], targets: list[Tensor]) -> Tensor:
    if isinstance(output, Tensor):
        return nn.functional.cross_entropy(output, targets[0], label_smoothing=0.02)
    return detector_loss(output, targets[0], targets[1])


def _export(name: str, network: nn.Module, path: Path) -> None:
    if name == "detector":
        # The app needs chances, and training needs raw numbers.
        network = nn.Sequential(network, _Chances())
        export(network, torch.zeros(1, 3, 256, 320), path, ["centers", "corners"], True)
    else:
        size = (FACE_HEIGHT, FACE_WIDTH) if name == "reader" else (STACK_SIZE,) * 2
        network = nn.Sequential(network, nn.Softmax(dim=1))
        export(network, torch.zeros(1, 3, *size), path, ["chances"], False)


class _Chances(nn.Module):
    def forward(self, output: tuple[Tensor, Tensor]) -> tuple[Tensor, Tensor]:
        return torch.sigmoid(output[0]), output[1]
