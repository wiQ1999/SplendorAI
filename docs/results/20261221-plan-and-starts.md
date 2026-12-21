# A plan for every turn, and what the start changes

ID: 20261221-plan-and-starts · Status: przyjęte
Zastępuje: 20261220-strategy-of-alphazero (sections *What the habits are worth* and *Scoring sheet*)

A plan of five steps that a person can follow wins 82%, 62% and 45% of games against Greedy bots with 2, 3 and 4 players, where an equal bot would win 50%, 33% and 25%. It is clearly stronger than the scoring sheet it replaces. The start changes little: the number of players decides which cards to aim for, and the cards on the table move the results by a few percentage points.

The advice is in [the strategy guide](../strategy-guide.md), all numbers are in [the data file](20261221-plan-and-starts.json), and the method is in [AI lab](../ai-lab.md#strategies). Margins are 95% confidence intervals.

## The plan

The plan is a bot, `plan` in `plan.rs`, so each of its parts can be left out and measured. 3000 deals for each number of players, played from every seat. All other players are the same bot.

Wins against Greedy:

| Left out | 2 players | 3 players | 4 players |
|---|---|---|---|
| **Nothing** | **82.3% ± 1.0** | **62.5% ± 1.0** | **44.9% ± 0.9** |
| Nobles in the value of a card | 57.8% ± 1.2 | 41.5% ± 1.0 | 31.4% ± 0.8 |
| Collecting for chosen cards | 63.6% ± 1.2 | 38.4% ± 1.0 | 20.4% ± 0.7 |
| Preferring cards that take few turns | 68.4% ± 1.2 | 50.1% ± 1.0 | 32.7% ± 0.8 |
| Winning before anything else | 75.8% ± 1.1 | 52.5% ± 1.0 | 35.0% ± 0.9 |
| Waiting when a card costs more than it is worth | 73.9% ± 1.1 | 56.2% ± 1.0 | 42.8% ± 0.9 |
| Valuing a color less with each card of it | 75.0% ± 1.1 | 57.5% ± 1.0 | 44.0% ± 0.9 |
| Valuing colors that other cards cost | 74.0% ± 1.1 | 62.3% ± 1.0 | 45.8% ± 0.9 |
| Stopping an opponent who is about to win | 77.5% ± 1.1 | 57.2% ± 1.0 | 39.0% ± 0.9 |
| Reserving the wanted card | 82.1% ± 1.0 | 61.9% ± 1.0 | 44.8% ± 0.9 |

Wins against Evolved, which is stronger:

| Left out | 2 players | 3 players | 4 players |
|---|---|---|---|
| **Nothing** | **30.2% ± 1.2** | **27.5% ± 0.9** | **22.6% ± 0.7** |
| Nobles in the value of a card | 16.9% ± 0.9 | 13.1% ± 0.7 | 11.2% ± 0.6 |
| Collecting for chosen cards | 15.9% ± 0.9 | 14.8% ± 0.7 | 10.0% ± 0.5 |
| Preferring cards that take few turns | 19.7% ± 1.0 | 19.2% ± 0.8 | 13.4% ± 0.6 |
| Winning before anything else | 21.5% ± 1.0 | 20.4% ± 0.8 | 16.3% ± 0.7 |
| Waiting when a card costs more than it is worth | 20.5% ± 1.0 | 24.0% ± 0.9 | 20.8% ± 0.7 |
| Valuing a color less with each card of it | 22.0% ± 1.0 | 24.8% ± 0.9 | 21.5% ± 0.7 |
| Valuing colors that other cards cost | 23.2% ± 1.1 | 26.9% ± 0.9 | 23.3% ± 0.8 |
| Stopping an opponent who is about to win | 25.4% ± 1.1 | 25.9% ± 0.9 | 20.4% ± 0.7 |
| Reserving the wanted card | 28.6% ± 1.1 | 26.6% ± 0.9 | 21.8% ± 0.7 |

- **Three parts carry the plan:** nobles, collecting for a chosen card, and choosing one that takes few turns.
- **Reserving hardly helps this plan.** Against Greedy there is no clear effect, against Evolved at most 2 points, about as much as the margin. In a trial on an earlier version, reserving one expensive card early lowered the wins against Greedy for four players from about 40% to 30%. AlphaZero gains a lot from reserving, but it plans many turns ahead.
- **Nobles count when someone is about to win.** A first version of the bot forgot the 3 points of a noble when it checked whether a purchase wins or whether an opponent is about to win. Fixing this added 1 to 6 points to the wins.
- **The exact numbers matter little.** Other values close to the chosen ones gave similar results, so they were rounded to be easy to remember.

## Strength

All bots in one tournament on new deals: 11,200 games for two players, 6000 for three and 8000 for four. Ratings have Greedy fixed at 1000.

| Bot | Wins, 2 players | 3 players | 4 players | Rating, 2 / 3 / 4 players |
|---|---|---|---|---|
| AlphaZero | 97.4% ± 0.6 | 86.1% ± 1.4 | 77.2% ± 1.3 | 2075 / 1722 / 1593 |
| AlphaZero without search | 84.7% ± 1.3 | 68.8% ± 1.9 | 60.1% ± 1.5 | 1768 / 1565 / 1481 |
| Evolved | 63.8% ± 1.8 | 40.1% ± 2.1 | 22.8% ± 1.3 | 1406 / 1291 / 1196 |
| **Plan** | **55.2% ± 1.8** | **32.2% ± 1.9** | **23.4% ± 1.3** | **1290 / 1211 / 1203** |
| Tree with 256 answers | 48.4% ± 1.9 | 23.1% ± 1.7 | 7.8% ± 0.8 | 1200 / 1107 / 973 |
| Greedy | 34.6% ± 1.8 | 13.6% ± 1.4 | 9.1% ± 0.9 | 1000 / 1000 / 1000 |
| Tree with 8 answers | 13.1% ± 1.2 | 1.2% ± 0.5 | 0.1% ± 0.1 | 528 / 560 / 290 |
| Random | 3.0% ± 0.6 | 0.0% ± 0.1 | 0.0% ± 0.0 | 273 / 62 / −153 |

For two players the plan wins 87% of games against Greedy here, 30% against Evolved and 1.8% against AlphaZero. With four players it is as strong as Evolved. In an earlier tournament with the scoring sheet at the same tables, the plan was rated 1259 / 1195 / 1155 and the sheet 1127 / 1116 / 1093.

## What the start changes

AlphaZero gave up one way to get points and met its equals with all ways: 4000 games for each number.

| Given up | 2 players | 3 players | 4 players |
|---|---|---|---|
| *Equal chance* | *50%* | *33.3%* | *25%* |
| Nobles | 33.6% ± 1.5 | 23.2% ± 1.3 | 23.1% ± 1.3 |
| Cards of level 2 | 26.4% ± 1.4 | 14.8% ± 1.1 | 8.6% ± 0.9 |
| Cards of level 3 | 25.3% ± 1.3 | 11.7% ± 1.0 | 3.8% ± 0.6 |

The same deals were then split in two groups by what lay on the table, or by seat. No split moves a result by more than about 6 points. The clearest one: ignoring nobles costs more when at most one cheap card of level 2 (6 or 5 of one color, or 4 + 2 + 1) lies on the table.

| Wins without nobles | 2 players | 3 players |
|---|---|---|
| At most one cheap card of level 2 | 29.2% ± 2.5 | 20.5% ± 2.3 |
| Two or more | 35.4% ± 1.8 | 24.3% ± 1.6 |

With four players there is no such difference. There the third and fourth seat win 20.0% without nobles and the first two 26.3%, but the later seats win less often anyway, 23% against 27.5%.

What winners do after different starts, from 3000 games of AlphaZero against itself for each number of players:

- **Three or more cards of level 3 that cost 7, or 7 + 3:** winners get 0.6–1.1 points more from level 3.
- **Three or more cheap cards of level 2:** winners get 0.9–1.2 points more from level 2 and own 0.7–0.9 fewer cards of level 1. With two players fewer of them have a noble, 51% instead of 61%.
- **Nobles that need two colors, four of each:** fewer winners have a noble, 53% instead of 63% with two players.
- **Buyers of a level 3 card that costs 7** own 2.9, 2.8 and 1.8 cards of that color with 2, 3 and 4 players, and 1.3, 0.8 and 0.4 of each other color.

[The guide](../strategy-guide.md#cards-to-look-for-on-the-table) lists which cards from the first table are taken within six rounds.

## Habits, measured again

[The previous report](20261220-strategy-of-alphazero.md) forbade a habit only in the move that the bot was about to make. While thinking, the bot still counted on using the habit later, so it planned moves it could not make. Now the ban also covers its later moves in the search. The conclusions stay, but most habits turn out to be worth slightly less.

| Forbidden | 2 players | 3 players | 4 players |
|---|---|---|---|
| *Equal chance* | *50%* | *33.3%* | *25%* |
| Doing anything else when a card can be bought | **4.5% ± 1.3** | **3.9% ± 1.0** | **2.9% ± 0.7** |
| Buying cards of level 1 | **2.8% ± 1.0** | **5.3% ± 1.1** | **11.8% ± 1.4** |
| Reserving | **14.8% ± 2.2** | **9.6% ± 1.5** | **6.6% ± 1.1** |
| Doing anything else when a card with points can be bought | **16.4% ± 2.3** | **10.8% ± 1.6** | **10.1% ± 1.3** |
| Taking more than ten tokens and returning some | 47.9% ± 3.1 | **27.6% ± 2.3** | **16.1% ± 1.6** |
| Reserving a card that an opponent can buy | **41.0% ± 3.0** | **27.5% ± 2.3** | **20.9% ± 1.8** |
| Buying cards without points after the eighth card | **43.1% ± 3.1** | **29.5% ± 2.3** | 24.2% ± 1.9 |
| Taking two gems of one color | 49.8% ± 3.1 | 31.7% ± 2.4 | **22.4% ± 1.8** |
| Reserving from the deck | 52.0% ± 3.1 | 31.7% ± 2.4 | **19.6% ± 1.7** |
| Buying a fourth card of a color without points | 49.0% ± 3.1 | 31.9% ± 2.4 | 23.8% ± 1.9 |

Bold results differ from an equal chance by more than the margin.

## Limits

- All opponents were bots. People make other mistakes.
- The plan was tuned in games against Greedy and Evolved, so it may suit such opponents best. The deals reported here were not used for tuning.
- Few differences between starts are much larger than their margins. With 36 comparisons, one or two can appear by accident.
- What winners do after a given start is a correlation. It does not prove that doing the same makes others win.
- A bot without a way to get points shows how much AlphaZero relies on it, not how much a person gains from it.

## How to repeat

```bash
cargo build --release -p splendor-lab
cd training
uv run python -m splendor_training.strategy
uv run python -m splendor_training.strategy.publish --report ../docs/results/20261221-plan-and-starts.json
```
