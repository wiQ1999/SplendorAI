# A plan for every turn, and what the start changes

ID: 20261221-plan-and-starts · Status: przyjęte
Zastępuje: 20261220-strategy-of-alphazero (sections *What the habits are worth* and *Scoring sheet*)

A plan of five steps that a person can follow wins 81%, 58% and 39% of games against Greedy bots with 2, 3 and 4 players, where an equal bot would win 50%, 33% and 25%. It is clearly stronger than the scoring sheet it replaces. The start changes little: the number of players decides which cards to aim for, and the cards on the table move the results by a few percentage points.

The advice is in [the strategy guide](../strategy-guide.md), all numbers are in [the data file](20261221-plan-and-starts.json), and the method is in [AI lab](../ai-lab.md#strategies). Margins are 95% confidence intervals.

## The plan

The plan is a bot, `plan` in `plan.rs`, so each of its parts can be left out and measured. 3000 deals for each number of players, played from every seat. All other players are the same bot.

Wins against Greedy:

| Left out | 2 players | 3 players | 4 players |
|---|---|---|---|
| **Nothing** | **81.0% ± 1.0** | **58.3% ± 1.0** | **39.4% ± 0.9** |
| Nobles in the value of a card | 54.2% ± 1.3 | 38.0% ± 1.0 | 26.9% ± 0.8 |
| Collecting for chosen cards | 61.9% ± 1.2 | 35.2% ± 1.0 | 17.1% ± 0.7 |
| Preferring cards that take few turns | 66.6% ± 1.2 | 46.4% ± 1.0 | 28.2% ± 0.8 |
| Winning before anything else | 75.6% ± 1.1 | 51.6% ± 1.0 | 33.8% ± 0.8 |
| Waiting when a card costs more than it is worth | 72.9% ± 1.1 | 51.9% ± 1.0 | 37.5% ± 0.9 |
| Valuing a color less with each card of it | 73.2% ± 1.1 | 53.5% ± 1.0 | 38.8% ± 0.9 |
| Valuing colors that other cards cost | 72.2% ± 1.1 | 58.4% ± 1.0 | 40.5% ± 0.9 |
| Stopping an opponent who is about to win | 77.1% ± 1.1 | 56.4% ± 1.0 | 37.6% ± 0.9 |
| Reserving the wanted card | 80.8% ± 1.0 | 57.7% ± 1.0 | 39.0% ± 0.9 |

Wins against Evolved, which is stronger:

| Left out | 2 players | 3 players | 4 players |
|---|---|---|---|
| **Nothing** | **28.0% ± 1.1** | **25.2% ± 0.9** | **19.6% ± 0.7** |
| Nobles in the value of a card | 14.9% ± 0.9 | 11.0% ± 0.6 | 9.5% ± 0.5 |
| Collecting for chosen cards | 14.6% ± 0.9 | 13.6% ± 0.7 | 8.6% ± 0.5 |
| Preferring cards that take few turns | 18.2% ± 1.0 | 17.6% ± 0.8 | 11.3% ± 0.6 |
| Winning before anything else | 21.4% ± 1.0 | 20.1% ± 0.8 | 16.0% ± 0.7 |
| Waiting when a card costs more than it is worth | 18.8% ± 1.0 | 22.0% ± 0.9 | 18.0% ± 0.7 |
| Valuing a color less with each card of it | 19.9% ± 1.0 | 22.6% ± 0.9 | 18.8% ± 0.7 |
| Valuing colors that other cards cost | 21.5% ± 1.0 | 25.2% ± 0.9 | 20.5% ± 0.7 |
| Stopping an opponent who is about to win | 24.8% ± 1.1 | 25.4% ± 0.9 | 19.4% ± 0.7 |
| Reserving the wanted card | 26.3% ± 1.1 | 24.1% ± 0.9 | 18.8% ± 0.7 |

- **Three parts carry the plan:** nobles, collecting for a chosen card, and choosing one that takes few turns.
- **Reserving hardly helps this plan.** Against Greedy there is no clear effect, against Evolved at most 2 points. In a trial on an earlier version, reserving one expensive card early lowered the wins against Greedy for four players from about 40% to 30%. AlphaZero gains a lot from reserving, but it plans many turns ahead.
- **The exact numbers matter little.** Other values close to the chosen ones gave similar results, so they were rounded to be easy to remember.

## Strength

All bots in one tournament on new deals: 11,200 games for two players, 6000 for three and 8000 for four. Ratings have Greedy fixed at 1000.

| Bot | Wins, 2 players | 3 players | 4 players | Rating, 2 / 3 / 4 players |
|---|---|---|---|---|
| AlphaZero | 97.4% ± 0.6 | 86.1% ± 1.4 | 77.5% ± 1.3 | 2071 / 1715 / 1580 |
| AlphaZero without search | 84.6% ± 1.3 | 68.8% ± 1.9 | 60.4% ± 1.5 | 1761 / 1558 / 1469 |
| Evolved | 64.2% ± 1.8 | 40.6% ± 2.1 | 23.3% ± 1.3 | 1406 / 1288 / 1185 |
| **Plan** | **54.1% ± 1.8** | **30.7% ± 1.9** | **21.6% ± 1.3** | **1269 / 1188 / 1168** |
| Tree with 256 answers | 48.6% ± 1.9 | 23.5% ± 1.8 | 7.8% ± 0.8 | 1197 / 1105 / 955 |
| Greedy | 34.9% ± 1.8 | 14.0% ± 1.4 | 9.9% ± 0.9 | 1000 / 1000 / 1000 |
| Tree with 8 answers | 13.1% ± 1.2 | 1.4% ± 0.5 | 0.1% ± 0.1 | 525 / 573 / 245 |
| Random | 3.0% ± 0.6 | 0.0% ± 0.1 | 0.0% ± 0.0 | 269 / 56 / −169 |

For two players the plan wins 84% of games against Greedy here, 27% against Evolved and 1.5% against AlphaZero. In an earlier tournament with the scoring sheet at the same tables, the plan was rated 1259 / 1195 / 1155 and the sheet 1127 / 1116 / 1093.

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
