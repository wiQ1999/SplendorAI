import argparse
from pathlib import Path

from splendor_training.lab import DATA, REPOSITORY
from splendor_training.photos import components
from splendor_training.photos.train import NETWORKS, train


def main() -> None:
    parser = argparse.ArgumentParser(description="Trains the networks that read photos")
    parser.add_argument("networks", nargs="*", default=NETWORKS, metavar="NETWORK")
    parser.add_argument("--parts", type=Path, help="pictures of cards and tokens")
    parser.add_argument("--run", default="photos", help="folder of the run")
    parser.add_argument("--start", help="folder of a run whose networks to continue")
    parser.add_argument("--out", type=Path, default=REPOSITORY / "models" / "photos")
    parser.add_argument("--steps", type=int, help="replaces the usual length")
    options = parser.parse_args()
    parts = components.load(options.parts or DATA / "parts")
    start = DATA / options.start if options.start else None
    for name in options.networks:
        train(name, parts, DATA / options.run, options.out, start, options.steps)


if __name__ == "__main__":
    main()
