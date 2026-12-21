import { describe, expect, it } from 'vitest'
import type { Plan } from './api'
import { noteOn, valueParts } from './livePlan'
import { text } from './text'

const PLAN: Plan = {
  next: { step: 'collect', move: 'take DSE', card: null },
  wanted: [12, 40],
  cards: [
    { card: 12, value: 6.5, price: 4, turns: 2, cards: 3, nobles: 2 },
    { card: 40, value: 3, price: 5, turns: 4, cards: 0, nobles: 0 },
    { card: 0, value: 1, price: 0, turns: 0, cards: 0, nobles: 0 },
  ],
}

describe('live plan', () => {
  it('finds the profit and the goals', () => {
    expect(noteOn(PLAN, 12)).toMatchObject({ profit: 2.5, goal: 1 })
    expect(noteOn(PLAN, 40)).toMatchObject({ profit: -2, goal: 2 })
    expect(noteOn(PLAN, 0)?.goal).toBeNull()
  })

  it('says nothing about other cards or when it is off', () => {
    expect(noteOn(PLAN, 89)).toBeNull()
    expect(noteOn(PLAN, null)).toBeNull()
    expect(noteOn(null, 12)).toBeNull()
  })

  it('explains the value as the guide does', () => {
    const note = noteOn(PLAN, 12)!
    const parts = { base: 1, points: 1, nobles: 4, cards: 1.5, owned: -1 }
    expect(valueParts(note, 1)).toEqual(parts)
    expect(text.livePlan.explanation(note, 1)).toBe(
      'Value 6½: card 1, points 1, nobles 4, other cards 1½, owned −1. Price 4, profit +2½.',
    )
    expect(text.livePlan.explanation(noteOn(PLAN, 40)!, 2)).toBe(
      'Value 3: card 1, points 2. Price 5, profit −2.',
    )
  })
})
