"""Networks that find and recognise the parts of the game. Built on ResNet-18."""

from pathlib import Path

import torch
from splendor_photos.components import KINDS
from torch import Tensor, nn
from torch.nn import functional
from torchvision.models import (  # pyright: ignore[reportMissingTypeStubs]
    ResNet18_Weights,
    resnet18,
)

CELL = 4
"""Pixels of the photo per cell of the map that the detector returns."""
CORNER_SCALE = 32.0


class Detector(nn.Module):
    """Returns, per cell, how likely a center of each kind is, and 4 corners."""

    def __init__(self, width: int = 96) -> None:
        super().__init__()
        base = resnet18(weights=ResNet18_Weights.DEFAULT)
        self.stem = nn.Sequential(
            base.conv1, base.bn1, base.relu, base.maxpool, base.layer1
        )
        self.stages = nn.ModuleList([base.layer2, base.layer3, base.layer4])
        self.sides = nn.ModuleList(nn.Conv2d(c, width, 1) for c in (64, 128, 256, 512))
        self.smooth = nn.ModuleList(_block(width, width) for _ in range(3))
        self.centers = nn.Sequential(_block(width, width), nn.Conv2d(width, KINDS, 1))
        self.corners = nn.Sequential(_block(width, width), nn.Conv2d(width, 8, 1))
        # Nearly all cells are empty, so start by expecting that.
        nn.init.constant_(self.centers[1].bias, -4.6)  # pyright: ignore

    def forward(self, photos: Tensor) -> tuple[Tensor, Tensor]:
        features = [self.stem(photos)]
        for stage in self.stages:
            features.append(stage(features[-1]))
        merged = self.sides[3](features[3])
        for level in (2, 1, 0):
            larger = functional.interpolate(merged, scale_factor=2.0, mode="nearest")
            merged = self.smooth[level](self.sides[level](features[level]) + larger)
        return self.centers(merged), self.corners(merged) * CORNER_SCALE


def classifier(classes: int) -> nn.Module:
    network = resnet18(weights=ResNet18_Weights.DEFAULT)
    network.fc = nn.Linear(512, classes)
    return network


def detector_loss(output: tuple[Tensor, Tensor], target: Tensor, corners: Tensor):
    """`corners` holds offsets from the cell, with NaN where there is no center."""
    logits, offsets = output
    chance = torch.sigmoid(logits)
    is_center = target == 1
    found = (1 - chance) ** 2 * functional.logsigmoid(logits)
    empty = (1 - target) ** 4 * chance**2 * functional.logsigmoid(-logits)
    count = is_center.sum().clamp(min=1)
    focal = -torch.where(is_center, found, empty).sum() / count

    known = ~corners.isnan()
    wanted = corners[known]
    distance = functional.smooth_l1_loss(
        offsets[known], wanted, beta=2.0, reduction="sum"
    )
    return focal + 0.15 * distance / known.sum().clamp(min=1)


def export(
    network: nn.Module, example: Tensor, path: Path, names: list[str], resizable: bool
) -> None:
    """Saves a network for the app, with any number of images at once."""
    network = network.eval().cpu()
    axes = {0: "images", 2: "height", 3: "width"} if resizable else {0: "images"}
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.onnx.export(
        network, (example.cpu(),), path, input_names=["images"], output_names=names,
        dynamic_axes={"images": axes} | {name: axes for name in names if resizable},
        opset_version=17, dynamo=False,
    )  # fmt: skip


def _block(inputs: int, outputs: int) -> nn.Module:
    return nn.Sequential(
        nn.Conv2d(inputs, outputs, 3, padding=1, bias=False),
        nn.BatchNorm2d(outputs),
        nn.ReLU(inplace=True),
    )
