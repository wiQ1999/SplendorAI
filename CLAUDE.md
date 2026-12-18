# CLAUDE.md — Splendor AI

Splendor board game with several AI approaches, a web app for virtual and physical games, photo-based state reading, and strategy extraction. Goals and stages: `docs/decisions/20261218-project-vision.md`.

For general project info see README.md.

## Codebase map

| Path | Purpose |
|---|---|
| `crates/splendor-engine` | Rust rules engine — single source of truth for game logic |
| `crates/splendor-bots` | Rust bots (random, greedy, MCTS) and the arena for comparing them |
| `packages/splendor-engine` | Python bindings for the engine and bots, no game logic |
| `packages/splendor-server` | FastAPI server: game sessions, bot turns, serves the web app |
| `web` | React + TypeScript app |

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
cargo run --release --example arena -- 100 mcts:1000 greedy   # compare bots
npm --prefix web install                   # install web dependencies
npm --prefix web run build                 # build the web app served by the server
npm --prefix web test                      # web tests; also: run lint
uv run splendor                            # start the app, add --lan for other devices
```

## Key constraints

- Verify every change to game logic against `docs/game-rules.md`; update the document first if the rules change.
- The order of `Move::all()` is the model output layout — changing it invalidates trained models.
- `packages/splendor-engine/splendor_engine.pyi` is written by hand; update it with the bindings.
- Bots receive `Game::view`, never the full state. The server sends clients only what the person at the screen may see.
- Every visible text belongs in `web/src/text.ts`.
- Types in `web/src/api.ts` mirror `splendor_server/schemas.py`; change both together.
- Never use `Any` in type annotations — pyright runs in strict mode.
- Write readable code; comment only what the code cannot express.
- Never commit `.onnx` files directly — use Git LFS.
- Never commit scans or photos of game components — the artwork is copyrighted.
- Code, documentation and app text are in English; keep app text ready for translation.

## Reference docs

Read these before working on the relevant area:

| File | When to read |
|---|---|
| `docs/game-rules.md` | Implementing or modifying any game logic |
| `docs/architecture.md` | Changing the engine, package boundaries or dependencies |
| `docs/decisions/20261218-project-vision.md` | Starting a new stage or choosing technology |
