import type { GameState, LogEntry, Player } from './api'

export type Item =
  | { kind: 'token'; token: number }
  | { kind: 'card'; card: number }
  | { kind: 'back'; tier: number }
  | { kind: 'noble'; noble: number }

/** An element moving between two places marked with `data-spot`. */
export interface Flight {
  from: string
  to: string
  item: Item
}

/** What changed hands in the last move, so that players can see who took what. */
export function flightsBetween(before: GameState, after: GameState): Flight[] {
  const entry = after.log.at(-1)
  if (!entry || after.log.length !== before.log.length + 1) return []
  return [
    ...cardFlights(entry, before, after),
    ...tokenFlights(entry.seat, before, after),
    ...nobleFlights(entry, before),
  ]
}

/**
 * What the players hold while the elements are on their way: those that left a player are
 * gone, and those that are coming have not arrived yet.
 */
export function heldDuringFlights(before: GameState, after: GameState): Player[] {
  const fewer = (a: number[], b: number[]) => a.map((count, i) => Math.min(count, b[i]))
  const shorter = <T>(a: T[], b: T[]) => (a.length < b.length ? a : b)
  return after.players.map((player, seat) => {
    const old = before.players[seat]
    return {
      ...player,
      tokens: fewer(old.tokens, player.tokens),
      bonuses: fewer(old.bonuses, player.bonuses),
      points: Math.min(old.points, player.points),
      reserved: shorter(old.reserved, player.reserved),
      nobles: shorter(old.nobles, player.nobles),
    }
  })
}

function tokenFlights(seat: number, before: GameState, after: GameState): Flight[] {
  return after.players[seat].tokens.flatMap((count, token) => {
    const change = count - before.players[seat].tokens[token]
    const held = `tokens-${seat}-${token}`
    const bank = `bank-${token}`
    const [from, to] = change > 0 ? [bank, held] : [held, bank]
    return Array.from({ length: Math.abs(change) }, (): Flight => ({
      from,
      to,
      item: { kind: 'token', token },
    }))
  })
}

function cardFlights(entry: LogEntry, before: GameState, after: GameState): Flight[] {
  const [action, place = ''] = entry.move.split(' ')
  const { seat, card } = entry
  if (action === 'buy' && card !== null) {
    const owned = before.players[seat].bonuses
    const gem = after.players[seat].bonuses.findIndex((count, i) => count > owned[i])
    const from = place.startsWith('hand/')
      ? `hand-${seat}-${place.slice('hand/'.length)}`
      : `table-${place}`
    return [{ from, to: `cards-${seat}-${gem}`, item: { kind: 'card', card } }]
  }
  if (action === 'reserve') {
    const item: Item =
      card === null ? { kind: 'back', tier: Number(place[0]) } : { kind: 'card', card }
    const slot = after.players[seat].reserved.length - 1
    return [{ from: `table-${place}`, to: `hand-${seat}-${slot}`, item }]
  }
  return []
}

function nobleFlights(entry: LogEntry, before: GameState): Flight[] {
  if (entry.noble === null) return []
  const from = `noble-${before.nobles.indexOf(entry.noble)}`
  return [{ from, to: `nobles-${entry.seat}`, item: { kind: 'noble', noble: entry.noble } }]
}
