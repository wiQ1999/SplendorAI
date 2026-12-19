# AI lab

How the bots are trained and compared. Results are in the reports of [the first tournament](results/20261219-first-tournament.md) and of [the stronger AlphaZero](results/20261219-stronger-alphazero.md).

## Parts

| Part | Role |
|---|---|
| `crates/splendor-bots` | Every bot, and the models they use |
| `crates/splendor-lab` | The `lab` program: tournaments, evolution, games for training |
| `training` | PyTorch and LightGBM. A separate project, so the app does not need them |
| `models` | Trained models, in Git LFS |

All games are played in Rust. Python starts `lab`, reads the samples it wrote, trains a model, and hands it back.
A network exists twice: in `training/src/splendor_training/network.py` and `crates/splendor-bots/src/network.rs`. The tests in `training` check that both give the same numbers.

## Approaches

| Bot | How it chooses a move | How it learned |
|---|---|---|
| Random | Any legal move | – |
| Greedy | Best position after one move, scored with weights | Weights set by hand |
| Evolved | Same as greedy, with separate weights for 2, 3 and 4 players | Evolution (CMA-ES) over whole games |
| Trees | Best position after one move, scored by boosted trees | Who won from similar positions |
| Imitation | First choice of a network | Copying a search guided by the evolved weights |
| PPO | First choice of a network | Own games, from scratch, without a teacher or search |
| MCTS | Simulates many games with random moves | – |
| AlphaZero | Search guided by a network | Own games, starting from the imitation network |

The app offers AlphaZero with four lengths of thinking: the network alone, 0.1 s, 1.5 s and 5 s per move.

## Networks

- The input lists which of 2749 yes/no features are true, for example "the bank holds 3 rubies" or "I am 2 tokens short of card 57". Positions are seen from the player to move.
- Cards are identified by what they are, not by their slot. The order of cards on the table makes no difference.
- There are 230 outputs for moves, such as "buy card 57", and 4 for the chance of each seat to win.
- One network plays with 2, 3 and 4 players.

Changing `encoding.rs` invalidates trained networks, and changing `features.rs` invalidates trained trees.

## Commands

Build the lab first. Training data can take tens of gigabytes, so point `SPLENDOR_DATA` to a disk with enough space; the default is `training/data`.

```bash
cargo build --release -p splendor-lab
target/release/lab help

cd training
uv sync                        # downloads PyTorch with CUDA, about 2.5 GB
uv run train imitation         # every run resumes where it stopped
uv run train alphazero --start ../models/imitation.safetensors
uv run train ppo
uv run train trees --teachers "evolved policy,../models/ppo.safetensors policy,../models/alphazero.safetensors"
uv run train alphazero --help  # all settings
```

Evolution does not need Python: `target/release/lab evolve --players 2`. It prints weights for `crates/splendor-bots/src/evolved.rs`.

## Tournaments

```bash
target/release/lab tournament --players 2 --deals 50 \
  --bot greedy=greedy \
  --bot mcts=mcts,1000 \
  --bot alphazero=search,models/alphazero.safetensors,400
```

- **Same conditions.** Bots meet on shared deals and play each deal from every seat.
- **Two players:** every pair meets. **Three and four:** tables are drawn at random.
- **Rating.** An Elo scale with the greedy bot fixed at 1000. The chance to win a table is the strength of a bot divided by the total strength at that table. The margin is a 95% confidence interval from resampled deals.
- **Budgets** count iterations, not time, so a tournament can be repeated exactly. The report shows the measured time per move. Choose iterations that make the times equal.
- `--out` saves the settings, the seed, the code version and all results as JSON.

Ratings depend on who takes part. Compare them only within one tournament.

## Lessons

- **Judge evolved weights against a varied field.** Weights chosen by wins against three greedy bots won 81% of those games, yet lost to the same greedy bot at mixed tables. Evolution now ends with a league of all its checkpoints.
- **One weight must stay fixed during evolution.** Multiplying all weights by one number changes nothing, so the search drifted and fell apart.
- **Do not evaluate known positions again in a guided search.** When a new card was drawn, giving its moves an average prior worked better than asking the network again, because the search went deeper.
- **Tune the search before training longer.** Lowering `exploration` from 1.5 to 0.5 gave about 100 rating points for free, and better games to learn from.
