# Architecture

Goals, decisions and stages are described in [the project vision](decisions/20261218-project-vision.md).
This document covers only what exists in the repository.

## Structure

```
crates/splendor-engine        Rust: rules, game state, legal moves
        │
packages/splendor-engine      Python bindings (PyO3, built with maturin)

packages/splendor-core        legacy Python engine
        │
packages/splendor-cli         legacy terminal app
```

The Rust crate is the single source of truth for game logic. It does not depend on Python, so it can later be compiled to WebAssembly.
The bindings only translate types; they contain no rules.

The legacy packages are unrelated to the new engine and follow older, simplified rules. Do not extend them. They are removed once the web app replaces the terminal app.

## Engine concepts

- **Phases.** A turn is a sequence of small decisions: the action, returning tokens, choosing a noble. `legal_moves` always lists the choices for the current phase.
- **Reveals are separate from moves.** When a card leaves a deck, the game waits in the `Reveal` phase. The card is drawn at random or supplied from a physical table.
- **Decks have no order.** The state stores which cards are unseen, not their sequence, so nothing about future cards can leak to a bot.
- **Hidden information.** `view(player)` removes opponents' blind reservations. `determinize` fills unknown cards with random possible ones, which search algorithms need.
- **Fixed move list.** `Move::all()` lists all 72 moves in a stable order, which serves as the output layout for models. Changing it invalidates trained models.
- **Payments.** Generated purchases spend gems before gold. `buy_with_payment` records any other legal payment.

## Workspaces

- `Cargo.toml` defines the Rust workspace, `pyproject.toml` the `uv` workspace.
- Each Python package has its own `pyproject.toml` and declares workspace dependencies in its own `[tool.uv.sources]`. All share one virtual environment.
- `uv sync --all-packages` compiles the engine, and recompiles it when Rust sources change.

## Performance

Random playouts on a Ryzen 5 4600H, single thread, 2026-12-18:

| Engine | Moves per second |
|---|---|
| Rust | about 5,500,000 |
| Rust, called from Python for each move | about 120,000 |
| Legacy Python | about 16,000 |

Calling the engine move by move from Python loses most of the speed, so search and self-play loops belong in Rust.
Measure with `cargo run --release --example playouts`.
