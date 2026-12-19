import { describe, expect, it } from 'vitest'
import type { Catalog } from './api'
import {
  bankOf,
  earnedNobles,
  emptyPosition,
  freeCards,
  nextEmptySlot,
  withPlayerCount,
} from './position'

const card = (tier: number, bonus: number) => ({ tier, bonus, points: 0, cost: [0, 0, 0, 0, 0] })
const catalog: Catalog = {
  cards: [card(1, 0), card(1, 0), card(1, 1), card(2, 0)],
  nobles: [{ points: 3, requirement: [2, 0, 0, 0, 0] }],
  bots: [],
  reads_photos: false,
}

describe('position', () => {
  it('counts the bank from what players hold', () => {
    const position = emptyPosition(3)
    position.players[0].tokens = [2, 0, 0, 0, 0, 1]
    position.players[2].tokens = [4, 0, 0, 0, 0, 0]
    expect(bankOf(position)).toEqual([-1, 5, 5, 5, 5, 4])
  })

  it('offers only cards that are not placed yet', () => {
    const position = emptyPosition(2)
    position.table[0][1] = 0
    position.players[1].reserved = [{ tier: 1, card: 2, hidden: false }]
    expect(freeCards(position, catalog, 1)).toEqual([1])
    expect(freeCards(position, catalog)).toEqual([1, 3])
  })

  it('moves on to the next empty slot and wraps around', () => {
    const { table } = emptyPosition(2)
    expect(nextEmptySlot(table, { row: 2, slot: 3 })).toEqual({ row: 1, slot: 0 })
    table[2] = [0, 1, 2, 3]
    expect(nextEmptySlot(table, { row: 0, slot: 3 })).toEqual({ row: 1, slot: 0 })
    expect(nextEmptySlot([[1, 2, 3, 4]], { row: 0, slot: 0 })).toBeNull()
  })

  it('keeps entered players when their number changes', () => {
    const position = { ...emptyPosition(4), nobles: [0, 1, 2, 3, 4], current_player: 3 }
    position.players[1].tokens[0] = 3
    const smaller = withPlayerCount(position, 2)
    expect(smaller.players[1].tokens[0]).toBe(3)
    expect(smaller.nobles).toEqual([0, 1, 2])
    expect(smaller.current_player).toBe(1)
  })

  it('finds nobles that a player could have received', () => {
    const [player] = emptyPosition(2).players
    expect(earnedNobles(player, catalog, [0])).toEqual([])
    expect(earnedNobles({ ...player, cards: [0, 3] }, catalog, [0])).toEqual([0])
  })
})
