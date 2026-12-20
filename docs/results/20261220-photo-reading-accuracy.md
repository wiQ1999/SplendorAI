# Accuracy of photo reading

ID: 20261220-photo-reading-accuracy · Status: zastąpione
Zastąpione przez: 20261220-whole-table-accuracy

**Correction:** the numbers below cover only cards that were fully visible. 24 bought cards in these photos lay under others. They were neither read nor counted as missing, so "every card" was not true.

On 16 photos of a real table every card and noble was read correctly. Tokens were counted correctly for 32 of 43 colors, and all 11 mistakes were marked as uncertain in the app. How the networks work and are trained is described in [photo reading](../photo-reading.md).

## Photos of the table

Photos from a phone, 3–4 MB each, taken at various angles and showing four arrangements of the table. None of them was used in training.

| What | Read correctly | Mistakes without a warning |
|---|---|---|
| Cards | **203 of 203** | 0 |
| Nobles | **42 of 42** | 0 |
| Tokens, colors lying on the table | **32 of 43** (74%) | 0 |

A color counts as correct only when the sum of all its stacks is exact. Nine of the 11 mistakes are off by one token and two are off by two. Most of them are stacks of three or four tokens.

Six more colors were reported although they were not part of the game on the table: five were tokens visible in the game box and one was a token cut off by the edge of the photo. Two of these had no warning. Together with them the evaluation program shows 65.3% of 49 colors. One of the 11 mistakes also comes from a token in the box.

## Photos of single stacks

18 photos, each with one stack of one, five or seven tokens: 16 were read correctly. A red stack of seven was read as six, and a black one as six with a white stack that was not there.

## Composed photos

60 scenes that were not used in training, built from the same pictures of parts:

| What | Read correctly | Mistakes | Mistakes without a warning |
|---|---|---|---|
| Cards | 97.1% of 346 | 4 | 1 |
| Nobles | 100% of 79 | 2 | 0 |
| Tokens | 84.6% of 136 | 21 | 2 |

35 of the 60 photos were read without any mistake, compared with 16 in the second round.

## Training rounds

| Round | Cards | Nobles | Tokens, with the box | Flawless photos |
|---|---|---|---|---|
| First | 203 of 203 | 42 of 42 | 8.8% of 57 | 1 of 16 |
| Second | 202 of 203 | 41 of 42 | 48.9% of 47 | 3 of 16 |
| Third | 203 of 203 | 42 of 42 | 65.3% of 49 | 6 of 16 |

What helped, in the order of work:

- empty tables and surroundings from real photos as the background of composed scenes,
- a second look at the part of the photo where the game lies,
- token pictures with a rim of the right width, a narrow shadow under stacks and more stacks of two to four tokens.

## Limits

- All photos show one copy of the game, on one table, in one evening. Accuracy elsewhere may be lower.
- The mistakes in these photos showed what to improve, so the result is somewhat optimistic. New photos are needed for an independent check.
- The background in training comes from photos of single parts on the same table, including some photos of single stacks.
- There are only a few different arrangements of tokens, photographed several times.
- Bought cards that overlap were not measured.
