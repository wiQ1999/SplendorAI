import findings from './strategy.json'

export const PLAYER_COUNTS = [2, 3, 4] as const
export type PlayerCount = (typeof PLAYER_COUNTS)[number]

export type Habit = keyof typeof findings.habits

/** A part of the plan for every turn. */
export type Step = Exclude<keyof typeof findings.plan, 'whole'>

/** Wins after giving something up, next to the wins expected otherwise. */
export interface Loss {
  wins: number
  expected: number
  margin: number
}

/** How often the strongest bot beats its equals after giving up a habit. */
export function lossWithoutHabit(habit: Habit, players: PlayerCount): Loss {
  const { win_rate, win_rate_margin } = findings.habits[habit][players]
  return { wins: win_rate, expected: 1 / players, margin: win_rate_margin }
}

/** How often the plan beats the Greedy bot, whole and without a step. */
export function lossWithoutStep(step: Step, players: PlayerCount): Loss {
  const whole = findings.plan.whole[players]
  const { win_rate, win_rate_margin } = findings.plan[step][players]
  const margin = Math.hypot(win_rate_margin, whole.win_rate_margin)
  return { wins: win_rate, expected: whole.win_rate, margin }
}

export const planWins = (players: PlayerCount) => findings.plan.whole[players].win_rate

/** Whether the difference is larger than chance explains. */
export function isProven({ wins, expected, margin }: Loss): boolean {
  return Math.abs(wins - expected) > margin
}

/** Kinds of cards that players take early when they lie on the table at the start. */
export const wishes = (players: PlayerCount) => findings.wishes[players]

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
