import type { GameState } from './api'

export type Outcome = 'win' | 'loss'

const hasWon = (game: GameState, seat: number) => (game.rewards?.[seat] ?? 0) > 0

/** Seats of the people who care about the result: at a real table only the advised player. */
function people(game: GameState): number[] {
  const seats = game.players.map((_, seat) => seat)
  if (game.physical) return seats.filter((seat) => seat === game.viewer)
  return seats.filter((seat) => game.players[seat].kind === 'human')
}

/** How the game ended for the people at the screen, unless there are none or nobody won. */
export function outcomeOf(game: GameState): Outcome | null {
  if (game.phase !== 'finished') return null
  const seats = people(game)
  if (seats.length === 0) return null
  return seats.some((seat) => hasWon(game, seat)) ? 'win' : 'loss'
}

export interface Standing {
  seat: number
  name: string
  points: number
  won: boolean
}

/** Players from the best one. With equal points, fewer cards are better. */
export function standingsOf(game: GameState): Standing[] {
  const cards = (seat: number) => game.players[seat].bonuses.reduce((sum, count) => sum + count, 0)
  return game.players
    .map(({ name, points }, seat) => ({ seat, name, points, won: hasWon(game, seat) }))
    .sort((a, b) => b.points - a.points || cards(a.seat) - cards(b.seat))
}

/** The only person whose result is shown, who can be called "you". */
export function onlyPerson(game: GameState): number | null {
  const seats = people(game)
  return seats.length === 1 ? seats[0] : null
}
