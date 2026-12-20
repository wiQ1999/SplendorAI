import type { Catalog, CoveredCard, GameState, PlayerPosition, Position } from './api'
import { GOLD, TOKENS } from './gems'

const SLOTS = 4
const TIERS = 3
const GEMS_IN_GAME: Record<number, number> = { 2: 4, 3: 5, 4: 7 }
const GOLD_IN_GAME = 5

export const nobleCount = (players: number) => players + 1

export const emptyPlayer = (): PlayerPosition => ({
  tokens: TOKENS.map(() => 0),
  cards: [],
  covered: [],
  reserved: [],
  nobles: [],
})

/** A new game before anything on the table is entered. */
export const emptyPosition = (players: number): Position => ({
  players: Array.from({ length: players }, emptyPlayer),
  table: Array.from({ length: TIERS }, () => Array<number | null>(SLOTS).fill(null)),
  nobles: [],
  current_player: 0,
  round: 0,
})

export const positionOf = (game: GameState): Position => ({
  players: game.players.map(({ tokens, cards, covered, reserved, nobles }) => ({
    tokens,
    cards,
    covered,
    reserved,
    nobles,
  })),
  table: game.table,
  nobles: game.nobles.filter((id) => id !== null),
  current_player: game.current_player,
  round: game.round,
})

/** Keeps what was already entered when the number of players changes. */
export function withPlayerCount(position: Position, count: number): Position {
  return {
    ...position,
    players: Array.from({ length: count }, (_, i) => position.players[i] ?? emptyPlayer()),
    nobles: position.nobles.slice(0, nobleCount(count)),
    current_player: Math.min(position.current_player, count - 1),
  }
}

/** Tokens of each color in the game. */
export const suppliesFor = (players: number): number[] =>
  TOKENS.map((_, token) => (token === GOLD ? GOLD_IN_GAME : GEMS_IN_GAME[players]))

/** Tokens left in the bank; negative when more were entered than the game has. */
export function bankOf(position: Position): number[] {
  return suppliesFor(position.players.length).map(
    (supply, token) =>
      supply - position.players.reduce((sum, player) => sum + player.tokens[token], 0),
  )
}

/** Cards of a tier that have not been placed anywhere yet. */
export function freeCards(position: Position, catalog: Catalog, tier?: number): number[] {
  const used = new Set([
    ...position.table.flat(),
    ...position.players.flatMap((player) => player.cards),
    ...position.players.flatMap((player) => player.reserved.map(({ card }) => card)),
  ])
  const covered = position.players.flatMap((player) => player.covered)
  const isLeft = (id: number) => {
    const look = catalog.cards[id]
    const hidden = covered.filter((card) => isAlike(card, look)).length
    const unused = cardsLike(look, catalog).filter((other) => !used.has(other)).length
    return !used.has(id) && unused > hidden
  }
  return catalog.cards.flatMap((card, id) =>
    isLeft(id) && (tier === undefined || card.tier === tier) ? [id] : [],
  )
}

/** Whether two cards look the same when only their top can be seen. */
const isAlike = (one: CoveredCard, other: CoveredCard) =>
  one.tier === other.tier && one.bonus === other.bonus && one.points === other.points

export const cardsLike = (look: CoveredCard, catalog: Catalog): number[] =>
  catalog.cards.flatMap((card, id) => (isAlike(card, look) ? [id] : []))

/** One of each group of cards that differ only in their cost. */
export const oneOfEachLook = (ids: number[], catalog: Catalog): number[] =>
  ids.filter((id, i) =>
    ids.slice(0, i).every((other) => !isAlike(catalog.cards[id], catalog.cards[other])),
  )

/** Adds a bought card known by its top, which is enough to tell some cards apart. */
export function withBought(player: PlayerPosition, id: number, catalog: Catalog): PlayerPosition {
  const { tier, bonus, points } = catalog.cards[id]
  const look = { tier, bonus, points }
  return cardsLike(look, catalog).length === 1
    ? { ...player, cards: [...player.cards, id] }
    : { ...player, covered: [...player.covered, look] }
}

export interface Slot {
  row: number
  slot: number
}

/** The next empty slot in the order seen on the table, from the highest level down. */
export function nextEmptySlot(table: Position['table'], after: Slot): Slot | null {
  const order = table.flatMap((cards, row) => cards.map((_, slot) => ({ row, slot })))
  order.sort((a, b) => b.row - a.row || a.slot - b.slot)
  const start = order.findIndex(({ row, slot }) => row === after.row && slot === after.slot) + 1
  const rotated = [...order.slice(start), ...order.slice(0, start)]
  return rotated.find(({ row, slot }) => table[row][slot] === null) ?? null
}

/** Nobles whose required cards the player owns. */
export function earnedNobles(player: PlayerPosition, catalog: Catalog, nobles: number[]) {
  const cards = [...player.cards.map((id) => catalog.cards[id]), ...player.covered]
  const owned = (gem: number) => cards.filter(({ bonus }) => bonus === gem)
  return nobles.filter((id) =>
    catalog.nobles[id].requirement.every((count, gem) => owned(gem).length >= count),
  )
}
