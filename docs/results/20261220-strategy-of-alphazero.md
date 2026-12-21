# How AlphaZero plays

ID: 20261220-strategy-of-alphazero · Status: przyjęte
Zastąpione przez: 20261221-plan-and-starts (sections *What the habits are worth* and *Scoring sheet*)

AlphaZero wins mostly by patience: it reserves cards early, builds on cheap ones and passes up purchases that do not fit its plan. Without any one of these habits it wins at most 13% of games against itself for two players. Rules simple enough for a person lose most of its strength: a list of points for scoring moves plays slightly better than the Greedy bot, and a small decision tree much worse.

The advice drawn from this is in [the strategy guide](../strategy-guide.md), all numbers are in [the data file](20261220-strategy-of-alphazero.json), and the method is in [AI lab](../ai-lab.md#strategies).

## What the habits are worth

The bot had to give up one habit and then met its equals with all habits: 1000 games for two players, 1500 for three and 2000 for four. Everyone searched 400 iterations per move. Margins are 95% confidence intervals.

| Forbidden | 2 players | 3 players | 4 players |
|---|---|---|---|
| *Equal chance* | *50%* | *33.3%* | *25%* |
| Doing anything else when a card can be bought | **2.1% ± 0.9** | **3.3% ± 0.9** | **1.9% ± 0.6** |
| Buying cards of level 1 | **2.1% ± 0.9** | **2.4% ± 0.8** | **8.9% ± 1.2** |
| Reserving | **10.4% ± 1.9** | **7.4% ± 1.3** | **6.4% ± 1.1** |
| Doing anything else when a card with points can be bought | **12.6% ± 2.1** | **7.2% ± 1.3** | **6.3% ± 1.1** |
| Taking more than ten tokens and returning some | **43.3% ± 3.1** | **26.9% ± 2.2** | **15.7% ± 1.6** |
| Reserving a card that an opponent can buy | **37.2% ± 3.0** | **28.0% ± 2.3** | 23.2% ± 1.9 |
| Buying cards without points after the eighth card | **41.5% ± 3.1** | **29.0% ± 2.3** | 23.8% ± 1.9 |
| Taking two gems of one color | 49.2% ± 3.1 | **30.7% ± 2.3** | **22.2% ± 1.8** |
| Reserving from the deck | 52.3% ± 3.1 | 31.5% ± 2.3 | **20.2% ± 1.8** |
| Buying a fourth card of a color without points | 48.9% ± 3.1 | 32.0% ± 2.4 | 23.9% ± 1.9 |

Bold results differ from an equal chance by more than the margin. With 30 comparisons, one or two can do so by accident. The weakest of them is taking two gems with three players.

## How the games go

9000 games of the bot against itself, 3000 for each number of players.

| | 2 players | 3 players | 4 players |
|---|---|---|---|
| Rounds | 27.8 | 25.9 | 24.0 |
| Wins by seat, from the first | 53 / 47% | 33 / 33 / 34% | 28 / 27 / 24 / 22% |
| First purchase, round | 4.5 | 4.5 | 5.0 |
| First purchase is of level 1 | 94% | 93% | 78% |
| Reservations from the table by level 1 / 2 / 3 | 34 / 35 / 31% | 23 / 35 / 42% | 9 / 33 / 58% |
| Reserved cards bought later | 60% | 60% | 65% |
| Rounds between the two | 6.8 | 7.0 | 8.1 |

Share of turns by part of the game:

| Rounds | Take tokens (2 / 3 / 4 players) | Reserve | Buy |
|---|---|---|---|
| 1–5 | 54 / 54 / 56% | 28 / 28 / 29% | 19 / 18 / 15% |
| 6–10 | 40 / 44 / 49% | 21 / 20 / 21% | 39 / 37 / 30% |
| 11–15 | 36 / 41 / 50% | 16 / 15 / 17% | 48 / 44 / 33% |
| 16–20 | 33 / 38 / 49% | 16 / 16 / 18% | 52 / 47 / 34% |
| 21–25 | 29 / 30 / 42% | 19 / 21 / 20% | 52 / 48 / 38% |

Winners compared with the others:

| | 2 players | 3 players | 4 players |
|---|---|---|---|
| Cards | 12.4 vs 12.0 | 10.5 vs 10.1 | 7.3 vs 7.0 |
| Cards of level 3 | 1.5 vs 0.9 | 1.8 vs 1.1 | 2.4 vs 1.5 |
| Points from level 3 | 6.0 vs 3.7 | 7.5 vs 4.7 | 10.3 vs 6.4 |
| Has a noble | 58 vs 31% | 48 vs 26% | 11 vs 6% |
| Unused reservations at the end | 1.8 vs 2.6 | 1.7 vs 2.4 | 1.6 vs 2.5 |

Winners do not own clearly more cards, only better ones. With four players, level 3 cards worth 4 or 5 points that cost seven of one color are bought in about half of the games, and their buyers win 1.3–1.5 times as often as others. This is a correlation: whoever is ahead can also afford more.

## Value of cards and tokens

How much the chance to win grows when the player to move gets something for free after two rounds, in the opinion of the network. The guide [lists the best cards](../strategy-guide.md#which-cards-to-aim-for).

| Gift | 2 players | 3 players | 4 players |
|---|---|---|---|
| One gem | 2.6–3.1 | 2.3–2.5 | 2.3–2.7 |
| One gold | 5.9 | 4.9 | 5.7 |
| Average card of level 1 | 25.7 | 23.4 | 24.7 |
| Average card of level 2 | 34.9 | 36.1 | 43.9 |
| Average card of level 3 | 43.5 | 51.6 | 63.3 |

Numbers are percentage points. The same was measured after 8 and 14 rounds; late in the game cards of level 1 are worth less, and a gem more.

## Decision tree

The tree rates every possible move from 0 to 100 and the highest rating wins. This one has eight answers:

```
Does the move reserve a card?
├─ yes → 3
└─ no: does it gain 4 or more points, with the noble?
   ├─ yes → 61
   └─ no: can you buy a card with points now?
      ├─ no: can you afford a card with 3 or more points after the move?
      │  ├─ yes → 41
      │  └─ no → 18
      └─ yes: does the move gain 2 or 3 points?
         ├─ yes → 28
         └─ no: is the best card you can buy now worth 3 or more points?
            ├─ yes → 6
            └─ no: will you be able to buy a card with 4 or more points after the move?
               ├─ yes → 31
               └─ no → 13
```

It reads well and plays badly. A rating is an average over many moves. At most one of a dozen possible reservations is good, so on average reserving looks poor and the tree never does it, although it is one of the most valuable habits. Many moves also share one rating, which leaves the choice between them to chance.

| Answers | Same choice as AlphaZero | Wins against Greedy, 2 / 3 / 4 players | Wins against Evolved |
|---|---|---|---|
| 4 | 18% | 0.9 / 0.1 / 0.0% | 0.0 / 0.1 / 0.0% |
| **8** | **23%** | **5.6 / 2.4 / 1.1%** | **0.2 / 0.7 / 0.2%** |
| 16 | 25% | 6.9 / 3.9 / 4.3% | 0.4 / 0.7 / 1.5% |
| 32 | 28% | 45.9 / 29.5 / 29.2% | 10.9 / 9.2 / 11.4% |
| 64 | 30% | 56.1 / 37.6 / 29.0% | 12.9 / 12.1 / 10.9% |
| 256 | 33% | 66.8 / 48.2 / 33.2% | 26.8 / 17.3 / 12.7% |

A random choice agrees with AlphaZero in 8% of decisions.

## Scoring sheet

The app and the guide therefore show a sheet with eight rules for adding points. Its weights were fitted to the choices of AlphaZero, rounded, and then chosen from a few variants by play against Greedy and Evolved.

All bots in one tournament on new deals: 11,200 games for two players, 6000 for three and 8000 for four. An average bot wins 50%, 33.3% and 25%. Ratings have Greedy fixed at 1000.

| Bot | Wins, 2 players | 3 players | 4 players | Rating, 2 / 3 / 4 players |
|---|---|---|---|---|
| **AlphaZero** | 97.5% ± 0.6 | 86.4% ± 1.4 | 78.6% ± 1.3 | 2062 / 1708 / 1574 |
| AlphaZero without search | 85.2% ± 1.3 | 69.8% ± 1.8 | 60.9% ± 1.5 | 1750 / 1554 / 1457 |
| Evolved | 65.7% ± 1.8 | 41.6% ± 2.1 | 25.9% ± 1.4 | 1377 / 1276 / 1190 |
| Tree with 256 answers | 52.8% ± 1.8 | 25.0% ± 1.8 | 8.8% ± 0.9 | 1196 / 1100 / 956 |
| **Scoring sheet** | 43.8% ± 1.8 | 25.3% ± 1.8 | 15.2% ± 1.1 | 1080 / 1109 / 1068 |
| Greedy | 37.9% ± 1.8 | 15.7% ± 1.5 | 11.0% ± 1.0 | 1000 / 1000 / 1000 |
| **Tree with 8 answers** | 14.0% ± 1.3 | 1.5% ± 0.5 | 0.2% ± 0.1 | 567 / 569 / 298 |
| Random | 3.1% ± 0.6 | 0.0% ± 0.1 | 0.0% ± 0.0 | 307 / 33 / −191 |

- **The sheet** is 70–110 rating points above Greedy. Against it alone, the sheet wins 63% of games for two players, 17% against Evolved and 0.5% against AlphaZero.
- **The tree with eight answers** loses 1500 points to AlphaZero for two players, 1140 for three and 1280 for four. It wins 7% of games against Greedy and none of 400 against AlphaZero.
- With four players the sheet beats even the tree with 256 answers.

## Limits

- The findings describe one bot playing against itself. People make other mistakes, so a habit may be worth more or less against them.
- A forbidden habit shows how much the bot relies on it, not how much a person gains by taking it up.
- Forbidding the reservation of cards that an opponent can buy also forbids some that the bot wants for itself.
- The values of cards come from the network without a search, for positions that cannot occur in a real game.
- Times per move in the data file were measured while other programs were running.

## How to repeat

```bash
cargo build --release -p splendor-lab
cd training
uv run python -m splendor_training.strategy
uv run python -m splendor_training.strategy.publish --report ../docs/results/20261220-strategy-of-alphazero.json
```
