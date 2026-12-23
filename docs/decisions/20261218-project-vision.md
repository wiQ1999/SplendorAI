# Project vision

ID: 20261218-project-vision · Status: przyjęte

Replaces the original direction (OpenSpiel + AlphaZero only, PySide6 GUI).

## Goals

1. A clear web app for playing Splendor against AI and for mirroring a game played on a real table.
2. Several AI approaches for 2–4 players, compared under identical conditions.
3. A photo reader that recognises the table and feeds the move advisor.
4. Human-usable strategies extracted from the strongest AI. This is the most important result, and it comes last because it depends on the others.

## Decided

| Area | Decision |
|---|---|
| Engine | Rewritten in Rust; existing Python code may be replaced freely |
| Rules | Full rules: the player chooses which tokens to return and which noble to take |
| Players | 2–4 from the start |
| AI objective | Probability of winning (first place only) |
| AI approaches | Random and greedy baselines, MCTS, evolved heuristics, PPO, AlphaZero, gradient-boosted trees, imitation pretraining |
| App | Web, phone-friendly, modern and minimal, original artwork |
| First version | Play against AI; real-table mode with manual input |
| Hints | Three best moves; with reasons where the bot can provide them |
| Hosting | Local computer and home network; public hosting chosen later from results ([draft](20261223-public-hosting.md)) |
| Photo reading | Free local model, trained mainly on synthetic images; manual correction always available |
| Strategy output | Written guide, decision tree, statistics and charts |
| Language | English, with app text ready for translation |
| Terminal app | Removed once the web app replaces it |
| Code | Readable, no unnecessary comments |

## Technology

Each item can change without affecting the goals.

| Area | Choice | Reason |
|---|---|---|
| Engine bindings | PyO3 + maturin | Training and the server use one engine from Python |
| Search (MCTS) | In Rust, next to the engine | Avoids crossing the Python boundary on every simulation |
| Training | PyTorch, export to ONNX ([changed](20261219-networks-in-rust.md)) | Keeps the app independent of the training stack |
| OpenSpiel | Dropped | The engine and algorithms are our own, so the adapter adds little |
| Server | FastAPI | Thin layer over the engine and bots |
| Frontend | React + TypeScript + Vite | Good fit for an interactive board on desktop and phone |
| Browser engine | WebAssembly build, only if hosting needs it | The Rust engine keeps this option open |

## Engine requirements

- **Chance is separate from actions.** Card reveals can come from a shuffled deck or be entered from a real table.
- **Hidden information is explicit.** Blind reservations are known only to their owner. Bots receive a player's view, never the full state.
- **Choices are steps.** Returning tokens and choosing a noble are separate decisions after the main action.
- **Illegal actions are rejected**, including taking gold directly and acting after the game ends.
- **The final round always ends the game**, even when its last player has no legal move. The former Python engine got this wrong.

## AI experiments

All bots share one interface: player view in, ranked moves out, optionally with win probability and reasons.

- Compare bots separately for 2, 3 and 4 players, on shared seeds with rotated seats.
- Report win rate with confidence intervals, a multiplayer rating, and time per move. Compare at equal time budgets.
- Store configuration, seed and code version with every result.
- Order by cost: baselines → MCTS → evolved heuristics → trees and imitation → PPO → AlphaZero.

### Hardware

| Resource | Available |
|---|---|
| CPU | Ryzen 5 4600H, 6 cores / 12 threads |
| GPU | GTX 1650 Ti, 4 GB VRAM |
| RAM | 31 GB |
| Disk | Training data and checkpoints on `E:`; `D:` has about 12 GB free |

Google Colab, on a single account, is the fallback for longer runs. Every training run must resume from a checkpoint.

## Real-table mode

The user enters the visible cards, nobles and tokens, then each move and each revealed card. Opponents' blind reservations stay unknown.
Any entry can be undone, and the full state can be corrected by hand.

## Photo reading

Details were settled later in [a separate decision](20261219-photo-reading.md).

1. Scan the cards, nobles and tokens of the owned base-game copy. Scans stay local and are not committed, because the artwork is copyrighted.
2. Generate synthetic scenes: varied scale, angle, perspective, background, lighting, blur, overlap and item count.
3. Fine-tune a pretrained detector, then identify each card. Check the model licence before choosing, as public hosting may restrict it.
4. Measure on **real** photos that are never used for training.

The model must also read **how many tokens** are in the bank and in front of each player, in every common arrangement:

- one stack per color, judged by its height,
- several stacks of the same color, added together,
- spread out or partly overlapping tokens.

Synthetic scenes therefore include random stack heights, splits and leaning stacks, labelled with the exact count.
Stack height is invisible from directly above, so the app asks for an angled photo, or a second one when the count is uncertain.
The known totals per color (4, 5 or 7 gems, 5 gold) serve as a check: the bank and all players must add up.

A photo fills in the same form as manual input, so the advisor works without it.

## Strategy extraction

- Statistics from AI games: card and noble value, openings, reservation timing, game length, differences by player count.
- A shallow decision tree imitating the strongest bot, reported with the playing strength it loses.
- A guide whose rules are each backed by a measured effect.

Findings describe how the strongest bot plays. They are not proof of optimal play.

## Stages

| # | Stage | Done when |
|---|---|---|
| 1 | Rust engine | Full rules covered by tests; speed measured against Python; project docs updated |
| 2 | Playable app | A 2–4 player game against baseline bots and MCTS can be finished on desktop and phone; terminal app and old Python engine removed |
| 3 | Real-table mode | A physical game can be recorded from start to finish with hints |
| 4 | AI lab | Tournaments are reproducible and every listed approach has a result |
| 5 | Photo reading | Accuracy on real photos is measured separately for cards, nobles and token counts, and the result feeds real-table mode |
| 6 | Strategies | Guide, decision tree and statistics are published in the repository |
