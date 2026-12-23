# CLAUDE.md — Splendor AI

Splendor board game with several AI approaches, a web app for virtual and physical games, photo-based state reading, and strategy extraction. Goals and stages: `docs/decisions/20261218-project-vision.md`.

For general project info see README.md.

## Codebase map

| Path | Purpose |
|---|---|
| `crates/splendor-engine` | Rust rules engine — single source of truth for game logic |
| `crates/splendor-bots` | Every bot and the models they use: encoding, networks, trees, search |
| `crates/splendor-lab` | The `lab` program: tournaments, evolution, games for training |
| `training` | PyTorch and LightGBM training; separate `uv` project with its own environment |
| `models` | Trained models (Git LFS) |
| `packages/splendor-photos` | Reads cards, nobles and tokens from photos |
| `packages/splendor-engine` | Python bindings for the engine and bots, no game logic |
| `packages/splendor-server` | FastAPI server: game sessions, bot turns, serves the web app |
| `web` | React + TypeScript app |
| `Dockerfile`, `deploy` | Running the app in a container, and a script that checks a running app |

## Essential commands

```bash
uv sync --all-packages                     # install everything, compiles the Rust engine
cargo test --workspace                     # Rust tests
cargo clippy --workspace --all-targets -- -D warnings
cargo fmt
uv run pytest                              # Python tests
uv run ruff check .                        # check files
uv run ruff format .                       # format files
uv run pyright .\packages\<directory>      # type checking
uv add --package <package-name> <dep>      # add a Python dependency
cargo run --release --example playouts     # engine benchmark
cargo run --release --example evaluations -- models/alphazero.safetensors   # network benchmark
cargo run --release -p splendor-lab -- tournament --bot greedy=greedy --bot mcts=mcts,1000   # compare bots
npm --prefix web install                   # install web dependencies
npm --prefix web run build                 # build the web app served by the server
npm --prefix web test                      # web tests; also: run lint
uv run splendor                            # start the app, add --lan for other devices
uv run python deploy/check.py http://localhost:8000   # check and measure a running app
cargo build --release -p splendor-lab      # needed before training and its tests
cd training; uv run pytest                 # training tests; also: ruff, pyright
cd training; uv run train <method>         # trees, imitation, ppo or alphazero
cd training; uv run python -m splendor_training.strategy   # how the strongest bot plays
cd training; uv run python -m splendor_training.photos --parts <folder>   # photo networks
cd training; uv run python -m splendor_training.photos.evaluate --photos <folder> --labels <folder>   # accuracy on real photos
```

## Key constraints

- Verify every change to game logic against `docs/game-rules.md`; update the document first if the rules change.
- `encoding.rs` and the order of `Move::all()` define the input and output of networks, `features.rs` the input of trees. Changing any of them invalidates trained models.
- A network exists in `splendor-bots/src/network.rs` and `splendor_training/network.py`; `record.rs` and `records.py` share a file layout. Change each pair together.
- `packages/splendor-engine/splendor_engine.pyi` is written by hand; update it with the bindings.
- Bots receive `Game::view`, never the full state. The server sends clients only what the person at the screen may see.
- Anything that takes long to compute goes through `splendor_server/tasks.py`, on a copy of the game. A change of the position must cancel its tasks.
- Settings of a device are in `splendor.toml`; list new ones in `splendor.example.toml` and `settings.py`.
- Every visible text belongs in `web/src/text.ts`.
- Types in `web/src/api.ts` mirror `splendor_server/schemas.py`; change both together.
- Never use `Any` in type annotations — pyright runs in strict mode.
- Write readable code; comment only what the code cannot express.
- `splendor_photos/images.py` prepares the input of the photo networks in training and in the app. Changing it invalidates them.
- `web/src/strategy.json` is written by `splendor_training.strategy.publish`; never edit it by hand.
- Models in `models/` are stored in Git LFS.
- Never commit scans or photos of game components — the artwork is copyrighted.
- Code, documentation and app text are in English; keep app text ready for translation.

## Reference docs

Read these before working on the relevant area:

| File | When to read |
|---|---|
| `docs/game-rules.md` | Implementing or modifying any game logic |
| `docs/architecture.md` | Changing the engine, package boundaries or dependencies |
| `docs/ai-lab.md` | Training, comparing or adding bots |
| `docs/strategy-guide.md` | Changing the advice in the app; update both together |
| `docs/photo-reading.md` | Training or measuring photo reading |
| `docs/raspberry-pi.md` | Changing how the app is built or run on the device |
| `docs/decisions/20261218-project-vision.md` | Starting a new stage or choosing technology |
