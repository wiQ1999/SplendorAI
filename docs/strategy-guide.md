# Strategy guide

How to play Splendor well: a plan for every turn, what to change depending on the start, and what AlphaZero, the strongest bot of this project, does. The same advice is in the app under *How to play well*.

Everything here was measured in games between bots, so it does not prove that there is no better way. The method, all numbers and limits are in the reports on [the plan and the start](results/20261221-plan-and-starts.md) and on [how AlphaZero plays](results/20261220-strategy-of-alphazero.md).

## Your plan for every turn

Go through the list from the top and do the first thing that is possible. To see the plan for your own table, turn on *Live plan* during a game: every card then shows its profit and how many turns away it is, and the card to collect for is marked.

1. **Win.** Buy the card that brings you to 15 points. Remember the 3 points of a noble.
2. **Stop an opponent who is about to win.** If an opponent can reach 15 points with a card from the table, buy or reserve that card.
3. **Buy the card with the highest profit.** The profit is the value of the card minus the tokens you pay. If every profit is below zero, do not buy yet.
4. **Reserve the card you want if an opponent can buy it now.** Only when it has 3 or more points and there is gold in the bank.
5. **Collect for the card you want.** This is the card with the most value for each turn it takes. Take gems that it needs, then gems for the next best card, then colors that you do not have.

### Value of a card

| | Points |
|---|---|
| Any card | 1 |
| Each point on it | +1 |
| Each noble that still needs its color | +2 |
| Each card on the table or in your hand for which you still need its color | +½ |
| Each card of its color that you have | −1 |

Example: a sapphire card with 1 point. Two nobles and three other cards need sapphires, and you have one sapphire card. Its value is 1 + 1 + 4 + 1½ − 1 = 6½, so buy it for up to 6 tokens.

### How many turns a card takes

Count the gems you miss after using your cards and gold. You need at least a third of them in turns, and as many turns as you miss gems of a single color. You save one turn if you can take two at once.

### How well it works

A bot that only follows this plan was put at a table where all others are Greedy bots, whole and without one of its parts. Results in brackets are within the margin of error.

| | 2 players | 3 players | 4 players |
|---|---|---|---|
| *Equal bot* | *50%* | *33%* | *25%* |
| **Whole plan** | **82%** | **63%** | **45%** |
| Without nobles in the value of a card | 58% | 41% | 31% |
| Taking any gems instead of collecting for a card | 64% | 38% | 20% |
| Ignoring how many turns a card takes | 68% | 50% | 33% |
| Without step 1, winning at once | 76% | 52% | 35% |
| Buying also at a loss | 74% | 56% | 43% |
| Without the −1 for colors you have | 75% | 57% | (44%) |
| Without the ½ for other cards | 74% | (62%) | (46%) |
| Without step 2, stopping an opponent | 78% | 57% | 39% |
| Without step 4, reserving | (82%) | (62%) | (45%) |

If the whole plan is too much to remember, keep three things: **collect for one chosen card, choose one that takes few turns, and prefer colors that nobles need.**

The plan is a good start, not the best play. It wins more than 80 games of 100 against Greedy for two players, but only 1 or 2 against AlphaZero.

## At the start

The plan is the same for every start. This is what the strongest bot changes. **The number of players matters most, the cards on the table only a little.**

AlphaZero had to give up one way to get points and then played against itself:

| It never uses | 2 players | 3 players | 4 players |
|---|---|---|---|
| *Equal chance* | *50%* | *33%* | *25%* |
| Nobles | 34% | 23% | 23% |
| Cards of level 2 | 26% | 15% | 9% |
| Cards of level 3 | 25% | 12% | 4% |

- **2 players:** build cheaply for long, and use all ways to get points. If the table shows at most one cheap card of level 2, nobles matter more: ignoring them then leaves 29% of wins.
- **3 players:** play a mix. Nobles are the least important of the three ways. If the table shows three or four cards of level 3 that cost 7 of one color, get one or two: winners then get about one point more from level 3.
- **4 players:** move to expensive cards early. Choose a level 3 card that costs 7 of one color, and buy cheap cards of that color for it. The bot has about two of them when it buys such a card, and few of other colors. Nobles matter least here, but the simple plan above still needs them.

A cheap card of level 2 costs 6 or 5 of one color, or 4 + 2 + 1.

### Cards to look for on the table

How often a card from the first table was bought or reserved within six rounds when AlphaZero played against itself:

| Card | Cost | 2 players | 3 players | 4 players |
|---|---|---|---|---|
| Level 1 | 2 + 1 | 97% | 100% | 97% |
| Level 1 | 3 of one color | 87% | 93% | 91% |
| Level 1, 1 point | 4 of one color | 79% | 81% | 78% |
| Level 1 | 1 + 1 + 1 + 1 | 79% | 94% | 76% |
| Level 1 | 2 + 2 | 67% | 75% | 75% |
| Level 2, 2 points | 4 + 2 + 1 | 62% | 53% | 62% |
| Level 2, 2 points | 5 of one color | 52% | 85% | 94% |
| Level 2, 3 points | 6 of one color | 14% | 73% | 98% |
| Level 3, 4 points | 7 of one color | 16% | 60% | 97% |
| Level 3, 5 points | 7 + 3 | 6% | 44% | 97% |

AlphaZero nearly always reserves the cards of level 2 and 3 first. For a simple plan that did not pay off: collect for them, and reserve only when an opponent can buy them.

### How the average winner of AlphaZero games ends

| | 2 players | 3 players | 4 players |
|---|---|---|---|
| Rounds | 27.8 | 25.9 | 24.0 |
| Cards of level 1 / 2 / 3 | 7.3 / 3.6 / 1.5 | 5.7 / 3.0 / 1.8 | 2.7 / 2.2 / 2.4 |
| Points from level 1 / 2 / 3 | 0.9 / 6.5 / 6.0 | 0.7 / 5.8 / 7.5 | 0.4 / 4.4 / 10.3 |
| Has a noble | 58% | 48% | 11% |

## What the strongest bot does

To see what a habit is worth, the bot had to give it up and then played against itself. An equal bot would win 50%, 33.3% and 25% of games. The further below, the more the habit matters. Results in brackets are within the margin of error.

| # | Habit | 2 players | 3 players | 4 players |
|---|---|---|---|---|
| 1 | **Do not buy a card just because you can** | 4.5% | 3.9% | 2.9% |
| 2 | **Start with cheap cards** | 2.8% | 5.3% | 11.8% |
| 3 | **Reserve cards that you plan to buy** | 14.8% | 9.6% | 6.6% |
| 4 | **Points can wait too** | 16.4% | 10.8% | 10.1% |
| 5 | Do not be afraid to exceed ten tokens | (47.9%) | 27.6% | 16.1% |
| 6 | Watch what your opponents can buy | 41.0% | 27.5% | 20.9% |
| 7 | Cards without points help late as well | 43.1% | 29.5% | (24.2%) |
| 8 | Take two gems of one color mainly with 4 players | (49.8%) | (31.7%) | 22.4% |
| 9 | Reserve from the deck only with 4 players | (52.0%) | (31.7%) | 19.6% |
| 10 | Do not worry about repeating a color | (49.0%) | (31.9%) | (23.8%) |

1. Collecting tokens or reserving for a better card is often the stronger move. The bot without this habit had to buy whenever it could.
2. The first purchase comes around round 5. It is a level 1 card in 93–94% of cases with 2 or 3 players, and in 78% with 4.
3. This pays off when you plan many turns ahead. The bot reserves in more than a quarter of its first five turns, and about five times per game. It later buys 60–65% of these cards, on average after 7–8 rounds. Losers end with more unused reservations (2.4–2.6) than winners (1.6–1.8).
4. Before taking a card with points, check if another move brings more.
5. You return the surplus, so a turn can swap gems you do not need. The bot returns about 1 token per game with 2 players, 2 with 3 and 4 with 4.
6. The bot sometimes reserves a card that an opponent could buy at once. It may also want the card for itself, so this is not the value of blocking alone.
7. This concerns players who already own eight cards.
8. Winners do it about 0.1 times per game with 2 players, 0.3 with 3 and 1.5 with 4.
9. Winners do it about 0.1 times per game with 2 players, 0.4 with 3 and 1.2 with 4.
10. A fourth card of the same color is neither a goal nor a mistake for the bot. The simple plan does better when it values repeated colors less.

## Most valuable cards

In each level the bot values cards that cost one color most:

| Card | Cost | 2 players | 3 players | 4 players |
|---|---|---|---|---|
| Level 3, 5 points | 7 of one color, 3 of another | +46% | +57% | +69% |
| Level 2, 3 points | 6 of one color | +40% | +44% | +56% |
| Level 1, 1 point | 4 of one color | +31% | +30% | +35% |
| Other cards of level 1 | | +25% | +22% | +23% |
| One gold | | +6% | +5% | +6% |
| One gem | | +3% | +2% | +2% |

The numbers say how much the chance to win grows when a player gets the card for free after two rounds. They are the opinion of the network, not results of games. What the card costs is not included, so compare cards within a level. The color of the card hardly matters.
