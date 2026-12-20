# Accuracy of scanning a whole table

ID: 20261220-whole-table-accuracy · Status: przyjęte
Zastępuje: 20261220-photo-reading-accuracy

With photos from several sides, 130 of 131 cards were read correctly, and every covered card and noble. Tokens were right for 38 of 41 colors held by players. With only two or three photos tokens are much weaker, so the app asks for a photo from the side of every player. How it works is described in [the decision](../decisions/20261220-whole-table-scan.md).

## Joined photos

35 photos of eight tables, joined per table. Every part must be read correctly and given to the right player.

| What | First tables (five) | New tables (three) |
|---|---|---|
| Whole cards | 80 of 81 | **50 of 50** |
| Covered cards | 12 of 12 | **7 of 7** |
| Nobles | 15 of 15 | **15 of 15** |
| Decks and reserved cards | 21 of 21 | **14 of 15** |
| Tokens of players, by color | 21 of 23 | **17 of 18** |
| Stacks that were not there | 2 | 2 |

The photos of the new tables came after the networks were designed, and none of them was used in training. They are the better test. All four stacks that were not there were marked as uncertain. Two wrong counts had no warning.

## How many photos are needed

Every possible set of two or three photos of one table, without the table that has no players:

| What | Two photos | Three photos |
|---|---|---|
| Whole cards | 94.6% | 98.2% |
| Covered cards | 93.1% | 96.6% |
| Nobles | 98.4% | 97.8% |
| Decks and reserved cards | 93.3% | 96.1% |
| Tokens, by color | **48.4%** | **66.8%** |

Most of these sets lack a photo from the side of some player. Stacks on the far side of the table are small and out of focus, so they are missed or miscounted. A set with a photo from every side does better than this average.

## Single photos

| What | Real photos (35) | Composed photos (60) |
|---|---|---|
| Whole cards | 94.4% of 465 | 99.3% of 444 |
| Covered cards | 96.4% of 55 | 95.1% of 267 |
| Nobles | 96.6% of 117 | 100% of 101 |
| Decks and reserved cards | 90.4% of 135 | 96.0% of 124 |
| Tokens, by color | 44.3% of 131 | 70.2% of 161 |

## Mistakes on the table

Two of the new tables were laid out wrongly. With all photos of a table the app found exactly these mistakes, and none on the third table:

| Table | Mistakes |
|---|---|
| First, three players | Five nobles instead of four; a player with four rubies and no cards |
| Second, four players | None |
| Third, three players | Five nobles instead of four; three cards of level 2 instead of four |

From a single photo of the second table it also reported a glass of water that was read as tokens. Further photos removed it.

## Limits

- All photos show one copy of the game in one home. Accuracy elsewhere may be lower.
- The limit below which a stack seen in few photos is dropped was chosen on these photos, the new ones included. This makes the results for tokens somewhat optimistic.
- The first tables were looked at many times while the method was developed.
- Labels were written by the author of the networks. The owner of the game provided the counts of tokens and approved the labels of the first tables.
- One table breaks the rules about the number of tokens, so its counts were "corrected" wrongly.

## How to repeat

```bash
cd training
uv run python -m splendor_training.photos.evaluate --photos <folder> --labels <folder>
uv run python -m splendor_training.photos.evaluate --parts <folder> --count 60
```
