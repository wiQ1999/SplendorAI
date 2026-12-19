# First tournament of all bots

ID: 20261219-first-tournament · Status: przyjęte

AlphaZero is the strongest bot for 2, 3 and 4 players. PPO reaches a similar level when both play without search. How the bots work is described in [AI lab](../ai-lab.md).

## Ratings

Greedy is fixed at 1000. Margins are 95% confidence intervals. Both search bots and MCTS had about 10 ms per move on one thread; the other bots need less than 1 ms.

| Bot | 2 players | 3 players | 4 players | Time per move |
|---|---|---|---|---|
| **AlphaZero** | **1922 ± 34** | **1704 ± 30** | **1635 ± 28** | 10–12 ms |
| PPO network with search | 1760 ± 34 | 1584 ± 34 | 1599 ± 29 | 11–14 ms |
| AlphaZero network alone | 1676 ± 32 | 1552 ± 31 | 1514 ± 28 | 0.03–0.07 ms |
| PPO | 1643 ± 29 | 1520 ± 32 | 1542 ± 29 | 0.03–0.07 ms |
| Trees | 1491 ± 31 | 1404 ± 31 | 1406 ± 29 | 0.5 ms |
| Imitation | 1423 ± 32 | 1279 ± 27 | 1241 ± 33 | 0.03–0.07 ms |
| Evolved | 1393 ± 32 | 1271 ± 34 | 1231 ± 33 | 0.01 ms |
| MCTS | 1297 ± 28 | 1220 ± 32 | 1201 ± 34 | 10 ms |
| Greedy | 1000 | 1000 | 1000 | 0.01 ms |
| Random | −231 ± 18 | −19 ± 29 | 13 ± 29 | 0.001 ms |

Ratings of different columns cannot be compared, because each is a separate tournament. With more players, chance matters more and the gaps shrink.

## Wins

Share of wins against the whole field. An average bot wins 50%, 33% and 25%.

| Bot | 2 players | 3 players | 4 players |
|---|---|---|---|
| AlphaZero | 90.5% ± 1.0 | 74.9% ± 1.5 | 57.7% ± 1.4 |
| PPO network with search | 78.7% ± 1.3 | 57.9% ± 1.7 | 52.1% ± 1.4 |
| AlphaZero network alone | 71.1% ± 1.5 | 54.1% ± 1.7 | 38.3% ± 1.4 |
| PPO | 67.8% ± 1.5 | 49.1% ± 1.8 | 43.0% ± 1.4 |
| Trees | 52.6% ± 1.6 | 34.3% ± 1.6 | 25.6% ± 1.3 |
| Imitation | 45.9% ± 1.6 | 22.2% ± 1.5 | 11.3% ± 0.9 |
| Evolved | 43.0% ± 1.6 | 20.5% ± 1.4 | 10.6% ± 0.9 |
| MCTS | 34.4% ± 1.6 | 17.4% ± 1.3 | 8.8% ± 0.8 |
| Greedy | 16.0% ± 1.2 | 5.4% ± 0.8 | 3.0% ± 0.5 |
| Random | 0% | 0% | 0% |

In games for two, AlphaZero won 69.0% against the PPO network with search, 79.5% against PPO, 93.2% against the trees, 97.6% against MCTS and 98.4% against the evolved weights.

## Value of thinking longer

The AlphaZero network with different numbers of search iterations, in a separate tournament:

| Iterations | Time per move | 2 players | 4 players |
|---|---|---|---|
| none | 0.05–0.08 ms | 1790 ± 131 | 1619 ± 127 |
| 50 | 1.5–3 ms | 1961 ± 137 | 1681 ± 121 |
| 200 | 5–8 ms | 2068 ± 131 | 1724 ± 125 |
| 800 | 19–25 ms | 2180 ± 130 | 1801 ± 117 |
| 3200 | 77–93 ms | 2265 ± 134 | 1878 ± 123 |

Each fourfold increase adds about 85–110 points for two players and 45–75 for four. It still pays at 3200 iterations, so the app, which searches for 1.5 s on several threads, plays stronger than the tables above show.

Without a network, MCTS needed 20,000 iterations (330 ms) to reach 1496 ± 112 for two players, about the level of the trees.

## Cost of training

On a Ryzen 5 4600H and a GTX 1650 Ti. PPO and AlphaZero ran side by side for about two hours, so each would be faster alone.

| Bot | Games | Time |
|---|---|---|
| Evolved | 2 million per player count, plus the league | about 2–4 min per player count |
| Imitation | 30,000 games of the teacher | about 16 min |
| PPO | 3.6 million, 241 million decisions | 2 h 10 min |
| AlphaZero | 363,000 | 3 h 6 min |
| Trees | 160,000 games of other bots | about 40 min |

## Conclusions

- **Learning beats hand-made rules by a wide margin**, and search adds to every network.
- **PPO is the surprise.** It started from nothing, needed no teacher, and its network alone matches or beats that of AlphaZero for four players.
- **AlphaZero had not stopped improving.** Its results for 3 and 4 players were still rising slowly at the end of training.
- **Trees are the best model that people can inspect.** The strongest signals are the lead in points, the lead in cards, the player's points, and the distance to a noble. This makes them a good start for strategy extraction.

## Limits

- Strength is relative to these bots. Nobody has measured it against strong people.
- Ratings at tables with 3 and 4 players assume that the chance to win depends only on the strength of each bot, not on who sits next to whom.
- Only one training run was made per approach. Another seed may shift the results.
- Games are cut after 200 rounds and split equally; this happened once in 40,500 games.

## How to repeat

The results as JSON, with every setting, lie next to this file: `20261219-first-tournament-<players>-players.json` and `20261219-search-depth-<players>-players.json`.
Code version `930e87b`, seed 20261219, deals 200 per pair, 3500 and 3000. MCTS had 820, 650 and 540 iterations, the search bots 440:

```bash
target/release/lab tournament --players 2 --deals 200 --seed 20261219 \
  --bot random=random --bot greedy=greedy --bot evolved=evolved \
  --bot trees=trees,models/trees.safetensors \
  --bot imitation=policy,models/imitation.safetensors \
  --bot ppo=policy,models/ppo.safetensors \
  --bot mcts=mcts,820 \
  --bot alphazero=search,models/alphazero.safetensors,440 \
  --bot alphazero-network=policy,models/alphazero.safetensors \
  --bot ppo-search=search,models/ppo.safetensors,440
```

A repeated tournament gives the same games regardless of the number of threads. Only the measured times differ.
