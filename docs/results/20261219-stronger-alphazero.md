# Stronger AlphaZero

ID: 20261219-stronger-alphazero · Status: przyjęte

With better search settings and 140 more iterations of training, AlphaZero wins 68.9% of games for four, up from 57.7% in [the first tournament](20261219-first-tournament.md).

## Share of wins

The same field, deals and number of search iterations as in the first tournament. An average bot wins 50%, 33% and 25%.

| AlphaZero | 2 players | 3 players | 4 players | Time per move |
|---|---|---|---|---|
| Before | 90.5% ± 1.0 | 74.9% ± 1.5 | 57.7% ± 1.4 | 10–12 ms |
| **Now** | **94.4% ± 0.8** | **79.2% ± 1.4** | **68.9% ± 1.3** | 10–11 ms |
| Network alone, before | 71.1% ± 1.5 | 54.1% ± 1.7 | 38.3% ± 1.4 | under 0.1 ms |
| Network alone, now | 76.9% ± 1.4 | 59.1% ± 1.7 | 49.8% ± 1.4 | under 0.1 ms |

The network alone, in a fraction of a millisecond, now matches the PPO network with search for two players and beats it for three and four.

## Ratings

Greedy is fixed at 1000. Margins are 95% confidence intervals.

| Bot | 2 players | 3 players | 4 players |
|---|---|---|---|
| **AlphaZero** | **2051 ± 38** | **1740 ± 32** | **1717 ± 28** |
| AlphaZero network alone | 1772 ± 34 | 1584 ± 31 | 1598 ± 28 |
| PPO network with search | 1748 ± 34 | 1554 ± 33 | 1546 ± 28 |
| PPO | 1638 ± 33 | 1485 ± 30 | 1498 ± 31 |
| Trees | 1500 ± 32 | 1387 ± 30 | 1381 ± 32 |
| Imitation | 1426 ± 33 | 1269 ± 27 | 1233 ± 31 |
| Evolved | 1393 ± 31 | 1252 ± 32 | 1231 ± 31 |
| MCTS | 1296 ± 30 | 1205 ± 31 | 1172 ± 36 |
| Greedy | 1000 | 1000 | 1000 |
| Random | −229 ± 18 | −29 ± 27 | 13 ± 28 |

## Where the gain comes from

A separate tournament with 440 search iterations per move:

| AlphaZero | 2 players | 3 players | 4 players |
|---|---|---|---|
| Old network, old settings | 1935 ± 94 | 1767 ± 84 | 1573 ± 71 |
| Old network, new settings | 2031 ± 96 | 1866 ± 84 | 1674 ± 72 |
| New network, new settings | 2115 ± 86 | 1938 ± 86 | 1810 ± 78 |

- **Search settings** gave about 100 points at no cost. `exploration` fell from 1.5 to 0.5 and the penalty for untried moves rose from 0.1 to 0.2, so the search follows the network more closely.
- **Training** gave about 70–135 points, most at tables of four. It took 4.5 hours and 420,000 games, with longer searches than before: 300 iterations for recorded moves and 60 for the others.

The settings were checked again with the new network at 400 and 3200 iterations. No other value was clearly better.

## Value of thinking longer

| Iterations | Time per move | 2 players | 4 players |
|---|---|---|---|
| none | 0.05–0.07 ms | 1599 ± 104 | 1701 ± 227 |
| 200 | 5–6 ms | 1854 ± 107 | 1789 ± 218 |
| 800 | 18–23 ms | 1925 ± 112 | 1846 ± 224 |
| 3200 | 75–92 ms | 2019 ± 114 | 1856 ± 226 |
| 12,800 | 310–360 ms | 2096 ± 114 | 1898 ± 217 |

At tables of four this tournament was too small to separate neighbouring rows. It shows the trend only.

The app offers four lengths of thinking: none, 0.1 s, 1.5 s and 5 s, the last three on several threads. The two longest were not measured in a tournament, because it would take many hours.

## Can it improve further?

Probably, but more slowly. The last hundred iterations raised the results against the starting network only slightly, at the level of noise, while direct matches against the previous networks still showed progress.

Options, from the most promising:

1. **Additions from [KataGo](https://github.com/lightvector/KataGo/blob/master/docs/KataGoMethods.md)**, such as correcting the value estimates of similar positions and adapting exploration to uncertainty. Each gave tens of points in Go. They fit the present code.
2. **Gumbel AlphaZero** learns from few search iterations, so the same hardware would produce more games.
3. **A league of opponents** instead of games only against itself, which may help with 3 and 4 players.
4. **A larger network.** Twice the width did not judge the saved games better and doubles the cost, so it needs far more games first.

MuZero is not worth trying: it learns the rules of a game, while this project has an exact engine.

## Limits

- Strength is relative to these bots. Nobody has measured it against strong people.
- Only one training run was made.
- Ratings of different tournaments cannot be compared.

## How to repeat

Code version `918e6ee`, seeds 20261219, 20261220 and 20261221. Every setting is in the JSON files next to this report: `20261219-stronger-alphazero-*`, `20261219-alphazero-progress-*` and `20261219-alphazero-depth-*`.
The PPO network with search keeps the old settings, `exploration=1.5,penalty=0.1`, so that the field matches the first tournament. The old AlphaZero network is `models/alphazero.safetensors` at commit `71b6e8a`.

```bash
cd training
uv run train alphazero --iterations 260 --full 300 --quick 60   # continues from iteration 120
```
