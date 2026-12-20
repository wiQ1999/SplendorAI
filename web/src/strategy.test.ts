import { describe, expect, it } from 'vitest'
import { gains, isProven, PLAYER_COUNTS, winsWithout } from './strategy'
import { text } from './text'

describe('findings about the strongest bot', () => {
  it('compare wins with an equal chance', () => {
    expect(winsWithout('reserving', 4).equal).toBe(0.25)
    expect(isProven('reserving', 4)).toBe(true)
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
      PLAYER_COUNTS.some((players) => isProven(habit, players))
    expect(habits.filter((habit) => !matters(habit))).toEqual(['repeating-colors'])
  })
})
