import { describe, expect, it } from 'vitest'
import type { PhotoPart, PhotoReading } from './api'
import { bankDifferences, tokensIn, withPlayer, withTable } from './photo'
import { emptyPosition } from './position'

const part = (kind: PhotoPart['kind'], id: number, count = 1): PhotoPart => ({
  kind,
  id,
  count,
  certainty: 1,
  corners: [],
})

const reading = (parts: PhotoPart[], lowest: (number | null)[] = []): PhotoReading => ({
  width: 100,
  height: 100,
  parts,
  table: [
    [0, 1, 2, 3].map((slot) => lowest[slot] ?? null),
    [null, null, null, null],
    [null, null, null, null],
  ],
})

describe('photo of the table', () => {
  it('fills in cards and as many nobles as the game has', () => {
    const photo = reading([0, 1, 2, 3, 4].map((id) => part('noble', id)), [7, 3])
    const position = withTable(emptyPosition(2), photo)
    expect(position.table[0]).toEqual([7, 3, null, null])
    expect(position.nobles).toEqual([0, 1, 2])
  })

  it('does not place a card that a player already has', () => {
    const before = emptyPosition(2)
    before.players[1].cards = [3]
    expect(withTable(before, reading([], [7, 3])).table[0]).toEqual([7, null, null, null])
  })

  it('adds up several stacks of one color', () => {
    const photo = reading([part('token', 3, 2), part('token', 3, 4), part('token', 5, 1)])
    expect(tokensIn(photo)).toEqual([0, 0, 0, 6, 0, 1])
  })

  it('compares the bank with the tokens of the players', () => {
    const position = emptyPosition(2)
    position.players[0].tokens = [1, 0, 0, 0, 0, 0]
    expect(bankDifferences(position, [3, 4, 4, 4, 2, 5])).toEqual([
      { token: 4, seen: 2, expected: 4 },
    ])
  })

  it('does not compare the bank when the photo does not show it', () => {
    expect(bankDifferences(emptyPosition(2), [0, 0, 0, 0, 0, 0])).toEqual([])
  })
})

describe('photo of a player', () => {
  it('replaces tokens, cards and nobles', () => {
    const before = emptyPosition(2)
    before.nobles = [4, 5]
    const photo = reading([part('token', 0, 3), part('card', 8), part('noble', 4), part('back', 2)])
    const position = withPlayer(before, 1, photo)
    expect(position.players[1]).toEqual({
      tokens: [3, 0, 0, 0, 0, 0],
      cards: [8],
      reserved: [{ tier: 2, card: null, hidden: true }],
      nobles: [4],
    })
    expect(position.nobles).toEqual([5])
  })

  it('keeps known reserved cards reserved', () => {
    const before = emptyPosition(2)
    before.players[0].reserved = [{ tier: 1, card: 8, hidden: false }]
    const { players } = withPlayer(before, 0, reading([part('card', 8), part('card', 9)]))
    expect(players[0].reserved).toEqual([{ tier: 1, card: 8, hidden: false }])
    expect(players[0].cards).toEqual([9])
  })
})
