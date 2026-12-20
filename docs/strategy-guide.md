# Strategy guide

How to play Splendor like AlphaZero, the strongest bot of this project. The same advice is in the app under *How to play well*.

It describes how this bot wins against itself. It does not prove that there is no better way. The method, all numbers and limits are in [the report](results/20261220-strategy-of-alphazero.md).

## Advice

To see what a habit is worth, the bot had to give it up and then played against itself. An equal bot would win 50%, 33.3% and 25% of games. The further below, the more the habit matters. Results in brackets are within the margin of error.

| # | Advice | 2 players | 3 players | 4 players |
|---|---|---|---|---|
| 1 | **Do not buy a card just because you can** | 2.1% | 3.3% | 1.9% |
| 2 | **Start with cheap cards** | 2.1% | 2.4% | 8.9% |
| 3 | **Reserve cards that you plan to buy** | 10.4% | 7.4% | 6.4% |
| 4 | **Points can wait too** | 12.6% | 7.2% | 6.3% |
| 5 | Do not be afraid to exceed ten tokens | 43.3% | 26.9% | 15.7% |
| 6 | Watch what your opponents can buy | 37.2% | 28.0% | (23.2%) |
| 7 | Cards without points help late as well | 41.5% | 29.0% | (23.8%) |
| 8 | Take two gems of one color mainly with more players | (49.2%) | 30.7% | 22.2% |
| 9 | Reserve from the deck only with 4 players | (52.3%) | (31.5%) | 20.2% |
| 10 | Do not worry about repeating a color | (48.9%) | (32.0%) | (23.9%) |

1. Collecting tokens or reserving for a better card is often the stronger move. The bot without this habit had to buy whenever it could.
2. The first purchase comes around round 5. It is a level 1 card in 93–94% of cases with 2 or 3 players, and in 78% with 4.
3. The bot reserves in more than a quarter of its first five turns, and about five times per game. It later buys 60–65% of these cards, on average after 7–8 rounds. Losers end with more unused reservations (2.4–2.6) than winners (1.6–1.8).
4. Before taking a card with points, check if another move brings more.
5. You return the surplus, so a turn can swap gems you do not need. The bot returns about 1 token per game with 2 players, 2 with 3 and 4 with 4.
6. The bot sometimes reserves a card that an opponent could buy at once. It may also want the card for itself, so this is not the value of blocking alone.
7. This concerns players who already own eight cards.
8. Winners do it about 0.1 times per game with 2 players, 0.3 with 3 and 1.5 with 4.
9. Winners do it about 0.1 times per game with 2 players, 0.4 with 3 and 1.2 with 4.
10. A fourth card of the same color is neither a goal nor a mistake.

## Which cards to aim for

**The more players, the more expensive the cards.** Games with more players leave each of them fewer cards, so each card has to bring more.

| Average winner | 2 players | 3 players | 4 players |
|---|---|---|---|
| Rounds | 27.8 | 25.9 | 24.0 |
| Cards of level 1 / 2 / 3 | 7.3 / 3.6 / 1.5 | 5.7 / 3.0 / 1.8 | 2.7 / 2.2 / 2.4 |
| Points from level 1 / 2 / 3 | 0.9 / 6.5 / 6.0 | 0.7 / 5.8 / 7.5 | 0.4 / 4.4 / 10.3 |
| Has a noble | 58% | 48% | 11% |

**Look for cards that cost one color.** In each level the bot values these most:

| Card | Cost | 2 players | 3 players | 4 players |
|---|---|---|---|---|
| Level 3, 5 points | 7 of one color, 3 of another | +46% | +57% | +69% |
| Level 2, 3 points | 6 of one color | +40% | +44% | +56% |
| Level 1, 1 point | 4 of one color | +31% | +30% | +35% |
| Other cards of level 1 | | +25% | +22% | +23% |
| One gold | | +6% | +5% | +6% |
| One gem | | +3% | +2% | +2% |

The numbers say how much the chance to win grows when a player gets the card for free after two rounds. They are the opinion of the network, not results of games. What the card costs is not included, so compare cards within a level. The color of the card hardly matters.

## Score your moves

When you are unsure, add up the points of each move you consider and choose the highest sum.

| What the move does | Points |
|---|---|
| Brings you to 15 points | +20 |
| Buys a card | +6 |
| Every point you gain, with the noble | +2 |
| Every noble that the bought card brings nearer | +2 |
| Every gem taken, without gold | +2 |
| Every point on the card you buy or reserve | +1 |
| Every point on the best card you could buy next turn | +1 |
| Every token missing for your nearest card with 3 or more points | −1 |

These points are a simple aid, not the way AlphaZero thinks. A bot that only follows them wins 63% of games against Greedy for two players, but nearly none against AlphaZero. Where the sheet and the advice above disagree, trust the advice.
