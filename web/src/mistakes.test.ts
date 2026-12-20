import { describe, expect, it } from 'vitest'
import type { Card, Catalog, MapPart } from './api'
import { mistakesIn } from './mistakes'

/** Six cards of each level, every one with its own look, and one that has a twin. */
const cards: Card[] = [1, 2, 3].flatMap((tier) =>
  [0, 1, 2, 3, 4, 5].map((points) => ({ tier, bonus: 0, points, cost: [0, 0, 0, 0, 0] })),
)
const TWIN = cards.push({ ...cards[0] }) - 1

const catalog: Catalog = {
  cards,
  nobles: [0, 1, 2, 3, 4].map(() => ({ points: 3, requirement: [3, 0, 0, 0, 0] })),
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

const board = [0, 1, 2].flatMap((row) =>
  [0, 1, 2, 3].map((column) => part('card', 6 * row + column, null, { slot: [row, column] })),
)
const nobles = [0, 1, 2, 3].map((id) => part('noble', id, null))
const table = [...board, ...nobles]

const tokens = (owner: number | null, counts: number[]) =>
  counts.flatMap((count, id) => (count > 0 ? [part('token', id, owner, { count })] : []))

/** What is wrong when three people play. */
const kinds = (parts: MapPart[]) => mistakesIn(parts, 3, catalog).map(({ kind }) => kind)

describe('mistakes on the table', () => {
  it('are not seen in a correct game', () => {
    expect(kinds(table)).toEqual([])
    const player = [part('card', 4, 0), part('covered', 5, 0), ...tokens(0, [0, 0, 0, 5, 0, 1])]
    expect(kinds([...table, ...player])).toEqual([])
  })

  it('include a wrong number of nobles', () => {
    const [mistake] = mistakesIn([...table, part('noble', 4, null)], 3, catalog)
    expect(mistake).toEqual({
      kind: 'nobles',
      parts: [12, 13, 14, 15, 16],
      count: 5,
      expected: 4,
    })
    expect(kinds(table.slice(0, -1))).toEqual(['nobles'])
  })

  it('include an empty place and a card in a wrong row', () => {
    const missing = table.filter((_, i) => i !== 5)
    expect(mistakesIn(missing, 3, catalog)).toMatchObject([{ kind: 'row', tier: 2, count: 3 }])
    const misplaced = part('card', 16, null, { slot: [1, 1] })
    expect(mistakesIn([...missing, misplaced], 3, catalog)).toMatchObject([
      { kind: 'row', tier: 3, count: 5 },
      { kind: 'row', tier: 2, count: 3 },
      { kind: 'misplaced', tier: 3, row: 2, parts: [15] },
    ])
  })

  it('include cards that exist only once', () => {
    expect(mistakesIn([...table, part('card', 0, 1)], 3, catalog)).toEqual([
      { kind: 'repeated', parts: [0, 16] },
    ])
    expect(kinds([...table, part('covered', TWIN, 1)])).toEqual([])
    expect(kinds([...table, part('covered', 1, 1)])).toEqual(['repeated'])
  })

  it('include more than a player may have', () => {
    const backs = [1, 1, 2, 3].map((tier) => part('back', tier, 0))
    expect(kinds([...table, part('card', 4, 0), ...backs])).toEqual(['reserved'])
    const rich = tokens(0, [3, 3, 3, 2])
    expect(kinds([...table, part('card', 4, 0), ...rich])).toEqual(['tokens'])
  })

  it('include tokens that do not add up', () => {
    const many = [part('card', 4, 0), part('card', 5, 1), ...tokens(0, [4]), ...tokens(1, [2])]
    expect(mistakesIn([...table, ...many], 3, catalog)).toMatchObject([
      { kind: 'supply', token: 0, count: 6, expected: 5 },
    ])
    expect(kinds([...table, ...tokens(null, [5, 5, 5, 5, 5, 4])])).toEqual(['supply'])
  })

  it('include nobles at a wrong place', () => {
    const owned = [4, 5, 10].map((id) => part('card', id, 0))
    const unclaimed = [...table, ...owned]
    expect(kinds(unclaimed)).toEqual(Array(4).fill('unclaimed'))
    const [first, ...others] = nobles
    const unearned = [...board, ...others, { ...first, owner: 1 }, part('card', 4, 1)]
    expect(kinds(unearned)).toEqual(['unearned'])
  })

  it('include tokens that no turns could give', () => {
    const only = (...counts: number[]) => kinds([...table, ...tokens(0, counts)])
    expect(only(0, 0, 0, 4)).toEqual(['unreachable'])
    expect(only(1)).toEqual(['unreachable'])
    expect(only(0, 0, 0, 2)).toEqual([])
    expect(only(3, 1, 1)).toEqual([])
    expect(only(2, 2, 2)).toEqual([])
    expect(only(0, 0, 0, 0, 0, 1)).toEqual(['gold'])
    const four = [...table, part('noble', 4, null), ...tokens(0, [0, 0, 0, 4])]
    expect(mistakesIn(four, 4, catalog)).toEqual([])
  })

  it('are not guessed from a photo of one player', () => {
    expect(kinds([part('card', 4, 0), ...tokens(0, [1, 1, 1])])).toEqual([])
  })
})
