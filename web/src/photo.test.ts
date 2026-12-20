import { describe, expect, it } from 'vitest'
import type { Catalog, MapPart } from './api'
import { areasIn, bankDifferences, bankIn, outlineOf, withMap, withSeat } from './photo'
import { emptyPosition } from './position'

const card = (tier: number, bonus: number, points: number) => ({
  tier,
  bonus,
  points,
  cost: [0, 0, 0, 0, 0],
})

const catalog: Catalog = {
  cards: [card(1, 0, 0), card(1, 0, 0), card(1, 0, 1), card(2, 1, 2), card(3, 2, 4)],
  nobles: [],
  bots: [],
  reads_photos: true,
}

const part = (kind: MapPart['kind'], id: number, owner: number | null, more = {}): MapPart => ({
  kind,
  id,
  count: 1,
  certainty: 1,
  corners: [],
  owner,
  slot: null,
  places: [],
  ...more,
})

describe('map of the table', () => {
  it('fills in the shared table', () => {
    const parts = [
      part('card', 1, null, { slot: [0, 2] }),
      part('card', 0, null),
      part('card', 3, null, { slot: [0, 1] }),
      part('back', 1, null),
      ...[0, 1, 2, 3].map((id) => part('noble', id, null)),
    ]
    const position = withMap(emptyPosition(2), parts, [0, 1], catalog)
    expect(position.table[0]).toEqual([0, null, 1, null])
    expect(position.table[1]).toEqual([3, null, null, null])
    // One too many, which the person has to decide about.
    expect(position.nobles).toEqual([0, 1, 2, 3])
    expect(position.players).toEqual(emptyPosition(2).players)
  })

  it('gives each area to its player', () => {
    const parts = [
      part('token', 3, 0, { count: 2 }),
      part('token', 3, 0, { count: 1 }),
      part('card', 3, 0),
      part('covered', 0, 0),
      part('covered', 2, 0),
      part('back', 3, 0),
      part('noble', 5, 1),
      part('noble', 4, null),
    ]
    const { players, nobles } = withMap(emptyPosition(2), parts, [1, 0], catalog)
    expect(players[1]).toEqual({
      tokens: [0, 0, 0, 3, 0, 0],
      // The only card that looks like this, so its cost is known as well.
      cards: [3, 2],
      covered: [{ tier: 1, bonus: 0, points: 0 }],
      reserved: [{ tier: 3, card: null, hidden: true }],
      nobles: [],
    })
    expect(players[0].nobles).toEqual([5])
    expect(nobles).toEqual([4])
  })

  it('remembers reserved cards that were already known', () => {
    const before = emptyPosition(2)
    before.players[0].reserved = [
      { tier: 2, card: 3, hidden: false },
      { tier: 1, card: 1, hidden: false },
    ]
    const parts = [part('back', 2, 0), part('card', 1, 0), part('card', 4, 0)]
    const [player] = withMap(before, parts, [0, 1], catalog).players
    expect(player.reserved).toEqual(before.players[0].reserved)
    expect(player.cards).toEqual([4])
  })

  it('keeps only the more certain of two equal cards', () => {
    const parts = [part('card', 0, null, { certainty: 0.4 }), part('card', 0, 1)]
    const position = withMap(emptyPosition(2), parts, [0, 1], catalog)
    expect(position.table[0]).toEqual([null, null, null, null])
    expect(position.players[1].cards).toEqual([0])
  })

  it('settles all seats when one is chosen', () => {
    expect(withSeat([0, 1, 2], 0, 1, 3)).toEqual([1, 2, 0])
    expect(withSeat([0, 1, 2], 1, 2, 2)).toEqual([0, 2, 1])
    expect(areasIn([part('noble', 0, 2), part('noble', 1, null), part('back', 1, 0)])).toEqual([0, 2])
  })
})

describe('bank in photos', () => {
  it('is compared with the tokens of the players', () => {
    const position = emptyPosition(2)
    position.players[0].tokens = [1, 0, 0, 0, 0, 0]
    expect(bankDifferences(position, [3, 4, 4, 4, 2, 5])).toEqual([
      { token: 4, seen: 2, expected: 4 },
    ])
  })

  it('is missing when only players have tokens', () => {
    expect(bankIn([part('token', 0, 1)])).toBeNull()
    expect(bankIn([part('token', 5, null, { count: 4 })])).toEqual([0, 0, 0, 0, 0, 4])
  })
})

describe('outline', () => {
  it('leaves out points inside', () => {
    const outline = outlineOf([[0, 0], [4, 0], [2, 1], [4, 4], [0, 4], [1, 2]])
    expect(outline).toHaveLength(4)
    expect(outline).not.toContainEqual([2, 1])
  })
})
