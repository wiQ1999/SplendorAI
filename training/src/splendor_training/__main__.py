import argparse
from dataclasses import fields
from pathlib import Path
from typing import Protocol

from splendor_training import alphazero, imitation, ppo, trees
from splendor_training.lab import DATA, REPOSITORY
from splendor_training.network import Shape

MODELS = REPOSITORY / "models"


class _Options(Protocol):
    method: str
    run: str | None
    out: Path | None
    start: Path | None
    hidden: int
    depth: int


def main() -> None:
    parser = argparse.ArgumentParser(description="Trains Splendor bots")
    methods = parser.add_subparsers(dest="method", required=True)
    settings = {
        "trees": trees.Settings,
        "imitation": imitation.Settings,
        "ppo": ppo.Settings,
        "alphazero": alphazero.Settings,
    }
    for name, kind in settings.items():
        method = methods.add_parser(
            name, formatter_class=argparse.ArgumentDefaultsHelpFormatter
        )
        method.add_argument("--run", help="folder of the run; resumes if it exists")
        method.add_argument("--out", type=Path, help="file for the trained model")
        method.add_argument("--start", type=Path, help="network to start from")
        method.add_argument("--hidden", type=int, default=Shape.hidden)
        method.add_argument("--depth", type=int, default=Shape.depth)
        for setting in fields(kind):
            default = setting.default
            flag = "--" + setting.name.replace("_", "-")
            method.add_argument(flag, type=type(default), default=default)

    arguments = parser.parse_args()
    options: _Options = arguments  # pyright: ignore[reportAssignmentType]
    chosen = settings[options.method]
    values = {f.name: getattr(arguments, f.name) for f in fields(chosen)}
    folder = DATA / (options.run or options.method)
    result = options.out or MODELS / f"{options.method}.safetensors"
    result.parent.mkdir(parents=True, exist_ok=True)
    shape = Shape(options.hidden, options.depth)

    match chosen(**values):
        case trees.Settings() as found:
            trees.train(found, folder, result)
        case imitation.Settings() as found:
            imitation.train(found, shape, folder, result)
        case ppo.Settings() as found:
            ppo.train(found, options.start, shape, folder, result)
        case alphazero.Settings() as found:
            alphazero.train(found, options.start, shape, folder, result)


if __name__ == "__main__":
    main()
