import { GEMS, LETTERS } from './gems'

/** Number of gems picked from each pile of the bank. */
export type Picks = number[]

/** Marks a corrected position in the history of a physical game. */
export const CORRECTION = 'correct'

/** A card or deck chosen on the screen. */
export interface Target {
  /** Text after "buy" or "reserve" in a move, e.g. "1/0", "2/deck" or "hand/1". */
  place: string
  card: number | null
  /** Owner of a reserved card; `null` for the table. */
  seat: number | null
}

export function isSameTarget(a: Target | null, b: Target): boolean {
  return a !== null && a.place === b.place && a.seat === b.seat
}

export const NO_PICKS: Picks = GEMS.map(() => 0)

export function takeMove(picks: Picks): string {
  return 'take ' + picks.map((count, gem) => LETTERS[gem].repeat(count)).join('')
}

export function picksOf(move: string): Picks {
  const letters = move.slice('take '.length)
  return GEMS.map((_, gem) => letters.split(LETTERS[gem]).length - 1)
}

function canLeadTo(picks: Picks, legalMoves: string[]): boolean {
  return legalMoves
    .filter((move) => move.startsWith('take '))
    .some((move) => picksOf(move).every((count, gem) => picks[gem] <= count))
}

/** Picks after tapping a pile: one more gem, or a fresh start if that is impossible. */
export function pickGem(picks: Picks, gem: number, legalMoves: string[]): Picks {
  const more = picks.map((count, i) => (i === gem ? count + 1 : count))
  if (canLeadTo(more, legalMoves)) return more
  if (picks[gem] > 0) return picks.map((count, i) => (i === gem ? 0 : count))
  const fresh = NO_PICKS.map((_, i) => (i === gem ? 1 : 0))
  return canLeadTo(fresh, legalMoves) ? fresh : picks
}
