# Game rules — Splendor

Reference spec for the game engine. Verified on 2026-12-18 against two publisher rulebooks:

- [10th anniversary edition, 2024](https://cdn.svc.asmodee.net/production-spacecowboys/uploads/2025/10/SCSPL01EN_SPLENDOR_RULES_LIGHT.pdf) — takes precedence, because it is newer and more precise
- Original edition, 2014 — not kept in the repository, because it is copyrighted

Rules marked **(project rule)** are not covered by either rulebook.

## Components

- **Tokens:** 7× each gem color (diamond, sapphire, emerald, ruby, onyx) + 5× gold
- **Cards:** 40 level-1, 30 level-2, 20 level-3 development cards
- **Nobles:** 10 noble tiles (3 prestige points each)

## Setup

- Shuffle each card deck separately and reveal 4 cards from each level.
- Reveal `num_players + 1` noble tiles; remove the rest from the game.
- Place the tokens in 6 separate piles.

| Players | Tokens per gem color | Noble tiles revealed |
|---|---|---|
| 2 | 4 | 3 |
| 3 | 5 | 4 |
| 4 | 7 | 5 |

There are always 5 gold tokens.

## Turn structure

The youngest player goes first; play proceeds clockwise.
Each player performs **exactly one** of the four actions per turn. The turn then continues in this order:

1. Replace the card taken from the table, if any.
2. Return tokens above the limit of 10.
3. Receive a noble, if one qualifies.

### Take different gems

Take 1 token each of 3 different gem colors. Gold can never be taken this way.

If fewer than 3 colors are available, take 2 tokens or even 1.
This exception applies only when the supply is short: a player may not take fewer by choice.
With 2 colors available, the player takes both. **(project rule)** The rulebook wording leaves this open; players commonly read it as taking as many as possible.

### Take two of the same gem

Take 2 tokens of the same gem color. The pile must hold at least 4 tokens *before* the action. Gold can never be taken this way.

### Reserve a card

Take 1 card into hand and receive 1 gold token.

- The card is either face-up on the table or the top card of any deck. A card drawn from a deck is not shown to other players.
- If no gold remains, the card is still reserved, without a token.
- A player holds at most 3 reserved cards. With 3 in hand, this action is unavailable.
- Reserved cards cannot be discarded; the only way to get rid of one is to buy it.
- Unbought reserved cards carry no penalty at the end of the game.

### Buy a card

Buy 1 face-up card from the table or 1 of the player's own reserved cards.

- Each bonus reduces the cost by 1 gem of its color. The cost can fall to 0, but never below.
- Gold replaces any gem, **even if the player holds a gem of that color**.
- Spent tokens, including gold, return to the supply.

### Replacing cards

A card taken from the table is replaced immediately with the top card of the same level. If that deck is empty, the slot stays empty.

## Token limit

A player may hold any number of tokens during the turn, but at most **10** at the end of it, gold included.
The player chooses which excess tokens to return. Any token may be returned, including gold and tokens just taken.
Exactly the excess is returned, never more.

## Nobles

Checked at the **end of each turn**. A noble visits a player whose bonuses (not tokens) meet its requirement.

- The visit is not an action and cannot be refused.
- At most **one noble per turn**. If several qualify, the player chooses one; the others may come on later turns.

## End of game

Triggered when a player has **15 or more prestige points** at the end of their turn.
Play continues until all players have had the same number of turns.

1. Most prestige points wins.
2. On a tie, the tied player with the fewest purchased development cards wins.
3. If still tied, the tied players share the victory.

## No available action (project rule)

- A player who cannot perform any of the four actions passes. Passing is never allowed otherwise.
- If every player passes in a row, the game ends in a **stalemate** and all players share the result equally.
- If the end of the game was already triggered, passing does not prevent it: the round completes and the normal scoring applies.

## Implementation notes

- Rewards: the winner receives 1; players sharing a victory or a stalemate split it equally.
- Every legal payment can be recorded, but the generated moves for bots always spend gems before gold. Deliberately spending gold instead of an owned gem is possible but not explored by AI.
