"""The Rust program must compute exactly what was trained here."""

from pathlib import Path

import numpy as np
import torch

from splendor_training import lab, records
from splendor_training.network import Network, Shape, load, log_policy, save
from splendor_training.run import DEVICE
from splendor_training.supervised import field, fit


def _network() -> Network:
    torch.manual_seed(1)
    network = Network(Shape(hidden=48, depth=2, value_hidden=16))
    with torch.no_grad():
        network.policy.weight.mul_(30.0)
    return network


def test_rust_and_python_agree_on_move_probabilities(tmp_path: Path) -> None:
    network = _network()
    save(network, tmp_path / "network.safetensors")
    lab.run(
        "rollout", "--network", tmp_path / "network.safetensors",
        "--games", 3, "--out", tmp_path / "samples.bin",
    )  # fmt: skip
    samples = records.read(tmp_path / "samples.bin", records.PLAYED)
    assert set(samples["players"]) == {2, 3, 4}

    network.to(DEVICE)
    with torch.no_grad():
        scores, _ = network(field(samples, "features", torch.int32))
        policy = log_policy(scores, field(samples, "actions", torch.int64)).exp()
    chosen = field(samples, "chosen", torch.int64).unsqueeze(1)
    expected = policy.gather(1, chosen).squeeze(1).cpu().numpy()
    np.testing.assert_allclose(samples["probability"], expected, rtol=1e-3)
    assert expected.min() < 0.1 < expected.max()


def test_rust_and_python_agree_on_chances(tmp_path: Path) -> None:
    """After one iteration, the search knows only the evaluation of the network."""
    network = _network()
    save(network, tmp_path / "network.safetensors")
    lab.run(
        "self-play", "--evaluator", tmp_path / "network.safetensors",
        "--full", 1, "--quick", 1, "--games", 3, "--out", tmp_path / "samples.bin",
    )  # fmt: skip
    samples = records.read(tmp_path / "samples.bin", records.SEARCHED)
    network.to(DEVICE)
    with torch.no_grad():
        _, scores = network(field(samples, "features", torch.int32))
    for players in (2, 3, 4):
        mine = samples["players"] == players
        expected = torch.softmax(scores[mine, :players], dim=1).cpu().numpy()
        found = samples["chances"][mine][:, :players]
        np.testing.assert_allclose(found, expected, rtol=1e-3)


def test_saved_network_is_restored(tmp_path: Path) -> None:
    network = _network()
    save(network, tmp_path / "network.safetensors")
    restored = load(tmp_path / "network.safetensors")
    for name, tensor in network.state_dict().items():
        assert torch.equal(tensor, restored.state_dict()[name])


def test_training_lowers_both_losses(tmp_path: Path) -> None:
    path = tmp_path / "samples.bin"
    lab.run(
        "self-play", "--evaluator", "evolved", "--full", 50, "--quick", 50,
        "--games", 30, "--out", path,
    )  # fmt: skip
    samples = records.read(path, records.SEARCHED)
    network = _network().to(DEVICE)
    optimizer = torch.optim.AdamW(network.parameters(), 3e-3)
    rng = np.random.default_rng(1)
    reports = [fit(network, optimizer, samples, 40, 256, 0.5, rng) for _ in range(3)]
    assert reports[-1]["policy_loss"] < 0.7 * reports[0]["policy_loss"]
    assert reports[-1]["value_loss"] < reports[0]["value_loss"]
