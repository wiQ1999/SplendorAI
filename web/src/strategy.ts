import findings from './strategy.json'

export const PLAYER_COUNTS = [2, 3, 4] as const
export type PlayerCount = (typeof PLAYER_COUNTS)[number]

export type Habit = keyof typeof findings.habits

export type Feature = keyof typeof findings.sheet

/** Points with which a person can score a move. */
export const sheet = Object.entries(findings.sheet) as [Feature, number][]

/** How often the strongest bot beats its equals after giving up a habit. */
export function winsWithout(habit: Habit, players: PlayerCount) {
  const { win_rate, win_rate_margin } = findings.habits[habit][players]
  return { wins: win_rate, margin: win_rate_margin, equal: 1 / players }
}

/** Whether the difference is larger than chance explains. */
export function isProven(habit: Habit, players: PlayerCount): boolean {
  const { wins, margin, equal } = winsWithout(habit, players)
  return Math.abs(wins - equal) > margin
}

export interface Gain {
  index: number
  gain: number
}

/** Cards or tokens from the most to the least valuable one. */
export function gains(kind: 'cards' | 'tokens', players: PlayerCount): Gain[] {
  const found: Record<string, number> = findings[kind][players]
  return Object.entries(found)
    .map(([index, gain]) => ({ index: Number(index), gain }))
    .sort((a, b) => b.gain - a.gain)
}
