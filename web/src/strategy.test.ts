import { describe, expect, it } from 'vitest'
import {
  gains,
  isProven,
  lossWithoutHabit,
  lossWithoutStep,
  PLAYER_COUNTS,
  planWins,
  wishes,
} from './strategy'
import { text } from './text'

describe('findings about the strongest bot', () => {
  it('compare wins with an equal chance', () => {
    const loss = lossWithoutHabit('reserving', 4)
    expect(loss.expected).toBe(0.25)
    expect(isProven(loss)).toBe(true)
  })

  it.each(PLAYER_COUNTS)('rank all cards and tokens for %i players', (players) => {
    const cards = gains('cards', players)
    expect(cards).toHaveLength(90)
    expect(cards[0].gain).toBeGreaterThan(cards[89].gain)
    expect(gains('tokens', players)).toHaveLength(6)
  })

  it('back every habit in the advice with a measured effect', () => {
    const habits = text.strategy.rules.flatMap(({ habit }) => habit ?? [])
    expect(new Set(habits).size).toBe(10)
    const matters = (habit: (typeof habits)[number]) =>
      PLAYER_COUNTS.some((players) => isProven(lossWithoutHabit(habit, players)))
    expect(habits.filter((habit) => !matters(habit))).toEqual(['repeating-colors'])
  })

  it.each(PLAYER_COUNTS)('show a plan and first cards for %i players', (players) => {
    expect(planWins(players)).toBeGreaterThan(1 / players)
    expect(lossWithoutStep('collecting', players).wins).toBeLessThan(planWins(players))
    expect(text.strategy.starts[players].length).toBeGreaterThan(0)
    const shares = wishes(players).map(({ taken }) => taken)
    expect(shares).toEqual([...shares].sort((a, b) => b - a))
  })
})
