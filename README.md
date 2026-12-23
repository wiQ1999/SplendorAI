# Splendor AI

An experimental project around the board game [Splendor](https://www.spacecowboys.fr/splendor). It aims to:

- compare different AI approaches for 2–4 players,
- provide a web app for playing against AI and for getting hints during a physical game,
- read the state of a physical game from photos,
- extract strategies that people can use.

**Current state:** you can play in the browser, on a computer or phone, with 2–4 people and bots in any mix. You can also record a game played on a real table and get move suggestions. There are eight bots, from a random one to AlphaZero, which can think for a shorter or longer time; [AI lab](docs/ai-lab.md) describes how they were trained and compared. The whole table can be filled in from a few photos, which also shows mistakes in how the game is laid out. Cards and nobles are read reliably, while tokens need a photo from the side of every player, as [the report](docs/results/20261220-whole-table-accuracy.md) shows. During a game, a live plan can show what each card is worth and what to do next; it can be turned on and off. The app also explains how to play well; the advice comes from measuring how AlphaZero wins, and the [strategy guide](docs/strategy-guide.md) has the details. The goals are in the [project vision](docs/decisions/20261218-project-vision.md).

## Requirements

- Python 3.13+
- [Git LFS](https://git-lfs.com/), for the trained models
- An x86 processor with AVX2 (nearly all made since 2015) or another architecture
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

### Settings

Copy `splendor.example.toml` to `splendor.toml` to change how far bots and hints look ahead, and how many of them are computed at once. More iterations make a bot stronger and slower. The app prints how long every task waited and how long it took, so the numbers can be fitted to the computer. Restart the app after a change.

### On a Raspberry Pi

The [Raspberry Pi guide](docs/raspberry-pi.md) sets up a new device and runs the app on it in a container. The same `Dockerfile` works on other computers with Docker.

### Physical games

Choose *Follow a physical game*, enter the nobles and cards on the table, and mark which player you are. Then record every move as it happens:

- when a card is replaced, the app asks which one was revealed,
- cards that opponents draw unseen stay unknown until they buy them,
- *Undo* takes back any entry, and *Correct* lets you fix the whole position,
- *Suggest moves* shows the three best moves on your turn.

### Python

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
