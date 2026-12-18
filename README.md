# Splendor AI

An experimental project around the board game [Splendor](https://www.spacecowboys.fr/splendor). It aims to:

- compare different AI approaches for 2–4 players,
- provide a web app for playing against AI and for getting hints during a physical game,
- read the state of a physical game from photos,
- extract strategies that people can use.

**Current state:** the rules engine is ready, written in Rust with Python bindings. The AI, the web app and photo reading are not implemented yet. See the [project vision](docs/decisions/20261218-project-vision.md) for the plan.

## Requirements

- Python 3.13+
- [uv](https://docs.astral.sh/uv/)
- [Rust](https://rustup.rs/) 1.85+; on Windows also the "Desktop development with C++" workload of Visual Studio

## Installation

```bash
git clone https://github.com/wiQ1999/SplendorAI.git
cd SplendorAI
uv sync --all-packages
```

## Usage

From Python:

```python
from splendor_engine import Game

game = Game(players=2, seed=1)
print(game.legal_moves())
game.play("take DSE")
```

A simple terminal game without AI, based on the older Python engine:

```bash
uv run splendor
```

## Contributing

Pull requests are welcome. For major changes, please open an issue first. Make sure all tests pass before submitting:

```bash
cargo test --workspace
uv run pytest
```

## License

[MIT](LICENSE.md)
