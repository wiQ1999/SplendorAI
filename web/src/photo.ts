import type { Catalog, Corners, MapPart, PhotoPart, PlayerPosition, Position } from './api'
import { GEMS, TOKENS } from './gems'
import { bankOf, emptyPlayer, nobleCount, withBought } from './position'

const LONGEST_SIDE = 4096
const SURE = 0.8
const MAX_RESERVED = 3

export const isUncertain = (part: { certainty: number }) => part.certainty < SURE

/** The areas of players found on the map, in the order of turns. */
export const areasIn = (parts: MapPart[]): number[] =>
  [...new Set(parts.flatMap(({ owner }) => (owner === null ? [] : [owner])))].sort()

/**
 * Gives an area to a player. Players sit in the order of turns, so this settles the
 * others as well, unless someone has nothing on the table yet.
 */
export function withSeat(seats: number[], area: number, seat: number, areas: number): number[] {
  const shift = seat - seats[area] + seats.length
  return areas === seats.length
    ? seats.map((old) => (old + shift) % seats.length)
    : seats.map((old, i) => (i === area ? seat : old === seat ? seats[area] : old))
}

const tokensOf = (parts: MapPart[]) =>
  TOKENS.map((_, color) =>
    parts
      .filter((part) => part.kind === 'token' && part.id === color)
      .reduce((sum, part) => sum + part.count, 0),
  )

/** Tokens that nobody has, if the photos show the bank. */
export function bankIn(parts: MapPart[]): number[] | null {
  const bank = tokensOf(parts.filter(({ owner }) => owner === null))
  return bank.some((count) => count > 0) ? bank : null
}

/** Fills in the position with everything on the map. `seats` tells whose each area is. */
export function withMap(
  position: Position,
  parts: MapPart[],
  seats: number[],
  catalog: Catalog,
): Position {
  const unique = withoutRepeated(parts)
  const shared = (kind: MapPart['kind']) =>
    unique.filter((part) => part.owner === null && part.kind === kind)
  const players = position.players.map((before, seat) => {
    const own = unique.filter(({ owner }) => owner !== null && seats[owner] === seat)
    return playerWith(own, before, catalog)
  })
  const earned = players.reduce((sum, player) => sum + player.nobles.length, 0)
  return {
    ...position,
    table: tableWith(shared('card'), catalog),
    nobles: shared('noble')
      .map(({ id }) => id)
      .slice(0, nobleCount(players.length) - earned),
    players,
  }
}

/** Every card and noble exists once, so the less certain of two must be a mistake. */
function withoutRepeated(parts: MapPart[]): MapPart[] {
  const seen = new Set<string>()
  return parts
    .toSorted((one, other) => other.certainty - one.certainty)
    .filter(({ kind, id }) => {
      if (kind !== 'card' && kind !== 'noble') return true
      const name = `${kind} ${id}`
      const isNew = !seen.has(name)
      seen.add(name)
      return isNew
    })
}

function tableWith(cards: MapPart[], catalog: Catalog): Position['table'] {
  const table = [0, 1, 2].map(() => Array<number | null>(4).fill(null))
  for (const { id, slot } of cards) if (slot) table[slot[0]][slot[1]] = id
  for (const { id } of cards.filter(({ slot }) => slot === null)) {
    const row = table[catalog.cards[id].tier - 1]
    const free = row.indexOf(null)
    if (free >= 0) row[free] = id
  }
  return table
}

/** Backs are reserved cards. Those known before stay known, and other cards are bought. */
function playerWith(parts: MapPart[], before: PlayerPosition, catalog: Catalog): PlayerPosition {
  const of = (kind: MapPart['kind']) => parts.filter((part) => part.kind === kind)
  const known = [...before.reserved]
  const faceDown = of('back').map(({ id: tier }) => {
    const index = known.findIndex((card) => card.tier === tier)
    return index < 0 ? { tier, card: null, hidden: true } : known.splice(index, 1)[0]
  })
  const faceUp = known.filter(({ card }) => of('card').some(({ id }) => id === card))
  const bought = of('card').filter(({ id }) => faceUp.every(({ card }) => card !== id))
  const player = {
    ...emptyPlayer(),
    tokens: tokensOf(parts),
    cards: bought.map(({ id }) => id),
    reserved: [...faceDown, ...faceUp].slice(0, MAX_RESERVED),
    nobles: of('noble').map(({ id }) => id),
  }
  return of('covered').reduce((all, { id }) => withBought(all, id, catalog), player)
}

export interface BankDifference {
  token: number
  seen: number
  expected: number
}

/** Colors whose tokens in the photos do not match what the players leave in the bank. */
export function bankDifferences(position: Position, seen: number[]): BankDifference[] {
  return bankOf(position).flatMap((expected, token) =>
    seen[token] === expected ? [] : [{ token, seen: seen[token], expected }],
  )
}

type Recognised = Pick<PhotoPart, 'kind' | 'id' | 'count'>

/** Short words written next to a recognised part. */
export function labelOf({ kind, id, count }: Recognised, catalog: Catalog): string {
  switch (kind) {
    case 'token':
      return String(count)
    case 'card':
    case 'covered':
      return String(catalog.cards[id].points || '')
    case 'noble':
      return String(catalog.nobles[id].points)
    case 'back':
      return '•'.repeat(id)
  }
}

/** The color of a part, as a class name. */
export function colorOf({ kind, id }: Recognised, catalog: Catalog): string {
  switch (kind) {
    case 'token':
      return TOKENS[id]
    case 'card':
    case 'covered':
      return GEMS[catalog.cards[id].bonus]
    default:
      return kind
  }
}

/** The smallest shape without hollows around all the points. */
export function outlineOf(points: Corners): Corners {
  const sorted = points.toSorted((a, b) => a[0] - b[0] || a[1] - b[1])
  const half = (ordered: Corners) => {
    const edge: Corners = []
    for (const [x, y] of ordered) {
      while (edge.length > 1) {
        const [[ax, ay], [bx, by]] = edge.slice(-2)
        if ((bx - ax) * (y - ay) - (by - ay) * (x - ax) > 0) break
        edge.pop()
      }
      edge.push([x, y])
    }
    return edge.slice(0, -1)
  }
  return [...half(sorted), ...half(sorted.toReversed())]
}

/** Turns any picture that the browser can open into a JPEG of a sensible size. */
export async function prepare(file: Blob): Promise<Blob> {
  const picture = await createImageBitmap(file)
  const scale = Math.min(1, LONGEST_SIDE / Math.max(picture.width, picture.height))
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(picture.width * scale)
  canvas.height = Math.round(picture.height * scale)
  canvas.getContext('2d')?.drawImage(picture, 0, 0, canvas.width, canvas.height)
  picture.close()
  return new Promise((resolve, reject) =>
    canvas.toBlob(
      (blob) => (blob ? resolve(blob) : reject(new Error('the photo is empty'))),
      'image/jpeg',
      0.92,
    ),
  )
}
