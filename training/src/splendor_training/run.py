"""State of a training run on disk, so that every run can be resumed."""

import json
import time
from pathlib import Path

import torch
from torch.optim import Optimizer

from splendor_training.network import Network, load, save

type Report = dict[str, float]

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")


class Run:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self._log = folder / "log.jsonl"
        self._state = folder / "optimizer.pt"
        self._start = time.monotonic()
        folder.mkdir(parents=True, exist_ok=True)

    def network_path(self, iteration: int) -> Path:
        return self.folder / f"network-{iteration:04}.safetensors"

    def samples_path(self, iteration: int) -> Path:
        return self.folder / f"samples-{iteration:04}.bin"

    def last_iteration(self) -> int | None:
        saved = sorted(self.folder.glob("network-*.safetensors"))
        return int(saved[-1].stem.split("-")[1]) if saved else None

    def restore(self, iteration: int, optimizer: Optimizer) -> None:
        if iteration > 0 and self._state.exists():
            optimizer.load_state_dict(torch.load(self._state, weights_only=True))

    def save(self, iteration: int, network: Network, optimizer: Optimizer) -> None:
        torch.save(optimizer.state_dict(), self._state)
        save(network, self.network_path(iteration))

    def open_network(self, iteration: int) -> Network:
        return load(self.network_path(iteration)).to(DEVICE)

    def report(self, iteration: int, values: Report) -> None:
        entry = {"iteration": iteration, "seconds": time.monotonic() - self._start}
        entry |= values
        with self._log.open("a", encoding="utf-8") as log:
            log.write(json.dumps(entry) + "\n")
        shown = "  ".join(f"{name} {value:.4g}" for name, value in values.items())
        print(f"{iteration:4}  {shown}", flush=True)
