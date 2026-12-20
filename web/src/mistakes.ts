import type { Catalog, MapPart } from './api'
import { GEMS, GOLD, MAX_TOKENS } from './gems'
import { areasIn, MAX_RESERVED } from './photo'
import { cardsLike, earnedNobles, emptyPlayer, nobleCount, suppliesFor } from './position'

const SLOTS = 4
const TIERS = [3, 2, 1]
/** Colors that must run out before anyone takes fewer than three tokens. */
const COLORS_TO_RUN_OUT = GEMS.length - 2

/** Something that cannot happen in a game, so it was laid out or read wrongly. */
export type Mistake = {
  /** What it is about, as places in the list of parts. */
  parts: number[]
} & (
  | { kind: 'nobles'; count: number; expected: number }
  | { kind: 'row'; tier: number; count: number; expected: number }
  | { kind: 'misplaced'; tier: number; row: number }
  | { kind: 'repeated' }
  | { kind: 'reserved'; area: number; count: number }
  | { kind: 'tokens'; area: number; count: number }
  | { kind: 'supply'; token: number; count: number; expected: number }
  | { kind: 'unearned'; area: number }
  | { kind: 'unclaimed'; area: number }
  | { kind: 'unreachable'; area: number }
  | { kind: 'gold'; area: number }
)

type Entry = MapPart & { index: number }

const placesOf = (parts: Entry[]) => parts.map(({ index }) => index)

const sumOf = (parts: Entry[]) => parts.reduce((sum, part) => sum + part.count, 0)

/** Checks the map against the rules. A map without the shared table is only a part of it. */
export function mistakesIn(map: MapPart[], players: number, catalog: Catalog): Mistake[] {
  const parts = map.map((part, index) => ({ ...part, index }))
  const shared = parts.filter(({ owner }) => owner === null)
  return [
    ...(shared.some(({ kind }) => kind === 'card') ? boardMistakes(parts, players, catalog) : []),
    ...repeated(parts, catalog),
    ...supplyMistakes(parts, players),
    ...areasIn(map).flatMap((area) => {
      const own = parts.filter(({ owner }) => owner === area)
      return playerMistakes(own, parts, area, players, catalog)
    }),
  ]
}

function boardMistakes(parts: Entry[], players: number, catalog: Catalog): Mistake[] {
  const mistakes: Mistake[] = []
  const nobles = parts.filter(({ kind }) => kind === 'noble')
  if (nobles.length !== nobleCount(players)) {
    const onTable = nobles.filter(({ owner }) => owner === null)
    mistakes.push({
      kind: 'nobles',
      parts: placesOf(onTable),
      count: nobles.length,
      expected: nobleCount(players),
    })
  }

  const cards = parts.filter(({ kind, owner }) => kind === 'card' && owner === null)
  for (const tier of TIERS) {
    const row = cards.filter(({ id }) => catalog.cards[id].tier === tier)
    if (row.length !== SLOTS)
      mistakes.push({
        kind: 'row',
        parts: placesOf(row),
        tier,
        count: row.length,
        expected: SLOTS,
      })
  }
  for (const { id, slot, index } of cards) {
    const { tier } = catalog.cards[id]
    if (slot && slot[0] + 1 !== tier)
      mistakes.push({ kind: 'misplaced', parts: [index], tier, row: slot[0] + 1 })
  }
  return mistakes
}

/** Every card and noble exists once, and so many cards share a look as there are in the game. */
function repeated(parts: Entry[], catalog: Catalog): Mistake[] {
  const groups = new Map<string, Entry[]>()
  const add = (name: string, part: Entry) =>
    groups.set(name, [...(groups.get(name) ?? []), part])
  for (const part of parts) {
    const { kind, id } = part
    if (kind === 'card' || kind === 'noble') add(`${kind} ${id}`, part)
    if (kind === 'card' || kind === 'covered') {
      add(`look ${cardsLike(catalog.cards[id], catalog)[0]}`, part)
    }
  }
  const isTooMany = ([name, group]: [string, Entry[]]) =>
    group.length >
    (name.startsWith('look') ? cardsLike(catalog.cards[group[0].id], catalog).length : 1)
  const found = [...groups].filter(isTooMany).map(([, group]) => placesOf(group))
  // The same card twice may also be one card too many with this look.
  return found
    .filter((places, i) =>
      found.every((other, j) => i <= j || !other.every((place) => places.includes(place))),
    )
    .map((places) => ({ kind: 'repeated', parts: places }))
}

function supplyMistakes(parts: Entry[], players: number): Mistake[] {
  const tokens = parts.filter(({ kind }) => kind === 'token')
  const showsBank = tokens.some(({ owner }) => owner === null)
  return suppliesFor(players).flatMap((expected, token): Mistake[] => {
    const stacks = tokens.filter(({ id }) => id === token)
    const count = sumOf(stacks)
    const isRight = showsBank ? count === expected : count <= expected
    return isRight ? [] : [{ kind: 'supply', parts: placesOf(stacks), token, count, expected }]
  })
}

function playerMistakes(
  own: Entry[],
  all: Entry[],
  area: number,
  players: number,
  catalog: Catalog,
): Mistake[] {
  const of = (kind: MapPart['kind']) => own.filter((part) => part.kind === kind)
  const mistakes: Mistake[] = []
  const reserved = of('back')
  if (reserved.length > MAX_RESERVED)
    mistakes.push({ kind: 'reserved', parts: placesOf(reserved), area, count: reserved.length })

  const stacks = of('token')
  const count = sumOf(stacks)
  if (count > MAX_TOKENS) mistakes.push({ kind: 'tokens', parts: placesOf(stacks), area, count })

  const bought = [...of('card'), ...of('covered')]
  const player = { ...emptyPlayer(), cards: bought.map(({ id }) => id) }
  for (const noble of all.filter(({ kind }) => kind === 'noble')) {
    const isEarned = earnedNobles(player, catalog, [noble.id]).length > 0
    if (noble.owner === area && !isEarned)
      mistakes.push({ kind: 'unearned', parts: [noble.index], area })
    if (noble.owner === null && isEarned)
      mistakes.push({ kind: 'unclaimed', parts: [noble.index], area })
  }

  // Without a purchase nothing was paid, so all tokens come straight from the bank.
  if (bought.length === 0) {
    const gold = stacks.filter(({ id }) => id === GOLD)
    const gems = stacks.filter(({ id }) => id !== GOLD)
    if (sumOf(gold) > reserved.length)
      mistakes.push({ kind: 'gold', parts: placesOf(gold), area })
    if (count < MAX_TOKENS && !canRunOut(all, players) && !isReachable(gems, players))
      mistakes.push({ kind: 'unreachable', parts: placesOf(gems), area })
  }
  return mistakes
}

function canRunOut(all: Entry[], players: number): boolean {
  const supplies = suppliesFor(players)
  const gone = GEMS.filter((_, gem) => {
    const held = all.filter(({ kind, id, owner }) => kind === 'token' && id === gem && owner !== null)
    return sumOf(held) >= supplies[gem]
  })
  return gone.length >= COLORS_TO_RUN_OUT
}

/** Whether turns of three different or two equal tokens can give exactly these gems. */
function isReachable(gems: Entry[], players: number): boolean {
  const counts = GEMS.map((_, gem) => sumOf(gems.filter(({ id }) => id === gem)))
  // Two equal tokens may be taken only from at least four.
  const pairs = Math.floor((suppliesFor(players)[0] - 4) / 2) + 1
  const search = (gem: number, left: number[]): boolean => {
    if (gem === left.length) {
      const total = left.reduce((sum, count) => sum + count, 0)
      return total % 3 === 0 && Math.max(...left) * 3 <= total
    }
    return Array.from({ length: pairs + 1 }, (_, pair) => left[gem] - 2 * pair)
      .filter((rest) => rest >= 0)
      .some((rest) => search(gem + 1, left.with(gem, rest)))
  }
  return search(0, counts)
}
