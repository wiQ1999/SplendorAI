import { describe, expect, it } from 'vitest'
import { NO_PICKS, pickGem, takeMove } from './moves'

const LEGAL = ['take DSE', 'take DSR', 'take SS', 'buy 1/0']

const pick = (gems: number[], legal = LEGAL) =>
  gems.reduce((picks, gem) => pickGem(picks, gem, legal), NO_PICKS)

describe('picking gems', () => {
  it('builds moves in notation order', () => {
    expect(takeMove(pick([2, 0, 1]))).toBe('take DSE')
    expect(takeMove(pick([1, 1]))).toBe('take SS')
  })

  it('removes a gem that cannot be taken twice', () => {
    expect(pick([0, 0])).toEqual(NO_PICKS)
  })

  it('starts over when the combination is impossible', () => {
    expect(pick([1, 1, 0])).toEqual([1, 0, 0, 0, 0])
    expect(pick([0, 1, 2, 3])).toEqual([0, 0, 0, 1, 0])
  })

  it('ignores piles that cannot be used at all', () => {
    expect(pick([4])).toEqual(NO_PICKS)
    expect(pick([4, 0], ['take D'])).toEqual([1, 0, 0, 0, 0])
  })
})
