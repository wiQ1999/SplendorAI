# Splendor AI

An experimental project around the board game [Splendor](https://www.spacecowboys.fr/splendor). It aims to:

- compare different AI approaches for 2–4 players,
- provide a web app for playing against AI and for getting hints during a physical game,
- read the state of a physical game from photos,
- extract strategies that people can use.

**Current state:** you can play in the browser, on a computer or phone, with 2–4 people and bots in any mix. There are three bots: random, greedy and Monte Carlo tree search. Learning bots, hints for physical games and photo reading are not implemented yet. See the [project vision](docs/decisions/20261218-project-vision.md) for the plan.

## Requirements

- Python 3.13+
- [uv](https://docs.astral.sh/uv/)
- [Rust](https://rustup.rs/) 1.85+; on Windows also the "Desktop development with C++" workload of Visual Studio
- [Node.js](https://nodejs.org/) 22.12+

## Installation

```bash
git clone https://github.com/wiQ1999/SplendorAI.git
cd SplendorAI
uv sync --all-packages
npm --prefix web install
npm --prefix web run build
```

## Usage

```bash
uv run splendor          # then open http://localhost:8000
uv run splendor --lan    # also reachable from phones in the home network
```

With `--lan`, anyone in the same network can open the app, so use it only in a network you trust.
Games are kept in memory and disappear when the server stops.

The engine can also be used from Python:

```python
from splendor_engine import Game

game = Game(players=2, seed=1)
print(game.legal_moves())
game.play("take DSE")
```

## Contributing

Pull requests are welcome. For major changes, please open an issue first. Make sure all tests pass before submitting:

```bash
cargo test --workspace
uv run pytest
npm --prefix web test
```

## License

[MIT](LICENSE.md)
