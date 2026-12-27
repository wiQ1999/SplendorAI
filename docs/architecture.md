# Architecture

Goals, decisions and stages are described in [the project vision](decisions/20261218-project-vision.md).
This document covers only what exists in the repository.

## Structure

```
crates/splendor-engine        rules, game state, legal moves
        │
crates/splendor-bots          bots, networks, trees, search ──── crates/splendor-lab ──── training
        │                                                        tournaments, games       PyTorch
packages/splendor-engine      Python bindings (PyO3, built with maturin)
        │
packages/splendor-server      FastAPI server, game sessions ──── packages/splendor-photos
        │  HTTP + JSON
web                           React app
```

The Rust engine is the single source of truth for game logic. The crates do not depend on Python, so they can later be compiled to WebAssembly.
The bindings only translate types. The server and the web app never decide what is legal; they use the move list from the engine.

## Engine concepts

- **Phases.** A turn is a sequence of small decisions: the action, returning tokens, choosing a noble. `legal_moves` always lists the choices for the current phase.
- **Reveals are separate from moves.** When a card leaves a deck, the game waits in the `Reveal` phase. The card is drawn at random or supplied from a physical table.
- **Decks have no order.** The state stores which cards are unseen, not their sequence, so nothing about future cards can leak to a bot.
- **Hidden information.** `view(player)` removes opponents' blind reservations. `determinize` fills unknown cards with random possible ones, which search algorithms need. A bought card whose cost is hidden is kept as a guess among the cards with the same level, gem and points; it gives way when that very card turns up.
- **Move list.** `Move::all()` lists all 72 moves in a stable order, which networks rely on, and gives each one a name.
- **Positions.** `Game::from_position` continues a game from what is visible on a table. The bank and deck sizes are derived, and impossible positions are rejected with a named reason.
- **Payments.** Generated purchases spend gems before gold. `buy_with_payment` records any other legal payment.

## Bots

- `Bot::rank` returns all legal moves from best to worst, with a win chance when the bot can estimate one.
- **MCTS** guesses hidden and upcoming cards anew in every iteration, so its tree describes sequences of moves instead of exact positions. Each player maximizes their own reward.
- **Guided search** (AlphaZero) works the same way, but a network suggests moves and estimates chances instead of random playouts.
- A search lasts a fixed number of iterations on one thread, so its results can be repeated. A `Stop` ends it early from another thread.
- Networks run in plain Rust on the processor. They are small, so moving positions to a graphics card would take longer than computing them.
- Models are `safetensors` files in `models/`. The server offers only bots whose models load, so the app also works without them.
- **Effects** are facts about what a move changes, such as points or a card that becomes affordable. They are computed from the rules, not from a bot's reasoning, so they work with every bot.

The approaches, training and tournaments are described in [AI lab](ai-lab.md).

## Server and web app

- A session holds one game in memory; the 100 most recently used are kept.
- `VirtualGame` is played by people and bots. `PhysicalGame` records a real table: revealed cards are entered by hand, opponents' blind reservations stay unknown until bought, and every change can be undone.
- The client asks for each bot move, which lets it control the pace.
- Every request carries the version of the position it refers to. A stale one is rejected with 409, and the client reloads the position.
- Hints come from a search of the strongest available bot and are given only to the person at the screen, on their turn. The game can go on while they are computed.
- The board always fits the window: rows of cards take the space that is left, and cards scale their contents with container units. Only the opened history extends below.
- A game that ends on the screen is followed by `Finale`: confetti for a win of any person, a breaking gem for a loss. `particles.ts` draws the pieces on a canvas and `styles.css` animates the rest, so their timing must match. Devices that ask for less motion get a still picture.
- Elements marked with `data-spot` are the start and end points of the animations of moves.
- In virtual games, a blind reservation is sent only when its owner is at the screen: the only human, or the human whose turn it is.

## Queue

Bot moves, hints and photos are computed by `tasks.py`, a queue inside the server process. Its threads run at the same time, because the engine and the photo networks work outside of Python's lock.

- The browser gets a ticket and asks about it until the result comes. The server delays each answer by up to a second, so quick results need only one request.
- A task is cancelled when the position changes, when its last ticket is given back, or when nobody has asked about it for some time.
- Tasks work on a copy of the game and check the version before they change anything.
- Numbers of iterations and workers come from `splendor.toml`, read by `settings.py`. `splendor.example.toml` lists the defaults.
- All games share the loaded models.

The reasons are in [the decision](decisions/20261223-computation-queue.md).

## Limit of new games

The server keeps the most recently used games, so one visitor could push out the games of others. `visitors.py` therefore allows a number of new games within a period of time, both set in `splendor.toml`. A refused visitor learns when to come back, and games already started are not affected.

Visitors are told apart by address, so people in one home network share the limit. Behind Cloudflare Tunnel the address comes from the `CF-Connecting-IP` header, which is believed only from the same computer and from the address set as `tunnel` in `splendor.toml`. Requests from the same computer without the header are not limited.

## Photo reading

- `splendor-photos` finds the parts of the game in a photo with three ONNX networks and knows nothing about rules or sessions.
- The server reads each photo separately, then joins the readings into one map of the table and divides it between players. It keeps nothing in between: the web app sends the readings back, so photos can be added later.
- The web app shows the map and the photos, lets the person correct them and fills in the same form as manual input.
- Training lives in `training`, which imports `splendor-photos`, so both prepare images in the same way.

See [photo reading](photo-reading.md).

## Workspaces

- `Cargo.toml` defines the Rust workspace, `pyproject.toml` the `uv` workspace.
- Each Python package has its own `pyproject.toml` and declares workspace dependencies in its own `[tool.uv.sources]`. All share one virtual environment.
- `uv sync --all-packages` compiles the engine, and recompiles it when Rust sources change.

## Limitations of physical games

- Purchases are recorded with gems spent before gold. If a player pays differently, use *Correct*.
- Games are lost when the server stops.

## Performance

Random playouts on a Ryzen 5 4600H, single thread, 2026-12-18, median of 7 runs:

| Engine | Moves per second |
|---|---|
| Rust | about 4,600,000–5,000,000 |
| Rust, called from Python for each move | about 100,000 |
| Former Python engine | about 13,000 |

Calling the engine move by move from Python loses most of the speed, so search and self-play loops belong in Rust.
Measure with `cargo run --release --example playouts`.
