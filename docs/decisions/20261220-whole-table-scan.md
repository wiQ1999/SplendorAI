# How a whole table is scanned

ID: 20261220-whole-table-scan · Status: przyjęte

Changes one rule of [how photos are read](20261219-photo-reading.md): a photo no longer has to show only the shared table or only the things of one player. The networks and the way they are trained stay the same in principle.

## Why

On a real table everything lies close together, so photographing each player separately was slow and often impossible. Players also put bought cards one under another, so that only the points and the gem stay in view. The first version did not read such cards at all.

## How it works

1. **Reading.** Each photo of the whole table is read separately. The detector has a new kind, a *covered card*, for a card of which only the top can be seen.
2. **Joining.** Cards have a known size, so every photo can be straightened into a view from above, in millimetres. Cards and nobles seen in two photos join them into one map. What glare hides in one photo is taken from another, and photos that disagree lower the certainty.
3. **Dividing.** The shared board is found first: three rows of cards, one per level, with decks at the end of the rows. Other cards are divided between players by distance and by the side they face. Tokens go to the nearest player, unless they form the bank.
4. **Checking.** The number of tokens of each color is known from the number of players. If the bank is in view, counts that do not add up are corrected when a photo leaves room for doubt, and marked as uncertain otherwise.
5. **Correcting.** The app shows the map and the photos. A tap on anything changes what it is or whose it is. The person tells which area is theirs, and the order of play settles the rest.

## Bought cards without a cost

A covered card is known by its level, gem and points. The level follows from the artwork. This is enough:

- points, bonuses, nobles and the number of cards are exact, so every bot sees the same position as before and trained models stay valid,
- in 20 of 40 combinations only one card fits, so its cost is known anyway,
- otherwise the engine keeps a guess among the cards that fit. Search bots draw a new guess for every simulated game, as they do for unknown reserved cards, and a guess gives way when that very card is revealed.

The only loss is that bots do not know exactly which cards are left in the decks.

## Rejected

- **One network that understands the whole table.** It would need thousands of photos of real games. Joining and dividing by geometry needs none and can be tested without photos.
- **Asking for a photo of each player.** It was the first version, and it was impractical.
- **Reading the cost of covered cards.** It is not in view.
