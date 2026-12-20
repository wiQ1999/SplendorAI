import type { Catalog, PhotoPart, PhotoReading, PlayerPosition, Position } from './api'
import { TOKENS } from './gems'
import { bankOf, nobleCount } from './position'

const LONGEST_SIDE = 4096
const SURE = 0.8
const MAX_RESERVED = 3

export const isUncertain = (part: PhotoPart) => part.certainty < SURE

const idsOf = (reading: PhotoReading, kind: PhotoPart['kind']) => [
  ...new Set(reading.parts.filter((part) => part.kind === kind).map((part) => part.id)),
]

/** Tokens seen in the photo: all stacks of one color added together. */
export const tokensIn = (reading: PhotoReading) =>
  TOKENS.map((_, color) =>
    reading.parts
      .filter((part) => part.kind === 'token' && part.id === color)
      .reduce((sum, part) => sum + part.count, 0),
  )

/** Replaces the cards and nobles on the shared table with those in the photo. */
export function withTable(position: Position, reading: PhotoReading): Position {
  const held = new Set(
    position.players.flatMap((player) => [
      ...player.cards,
      ...player.reserved.map(({ card }) => card),
    ]),
  )
  const taken = position.players.flatMap((player) => player.nobles)
  const nobles = idsOf(reading, 'noble').filter((id) => !taken.includes(id))
  return {
    ...position,
    table: reading.table.map((row) => row.map((id) => (held.has(id) ? null : id))),
    nobles: nobles.slice(0, nobleCount(position.players.length) - taken.length),
  }
}

/**
 * Replaces what a player has with what the photo shows. A card that lies elsewhere
 * is left there. Backs are cards reserved from a deck; other cards count as bought.
 */
export function withPlayer(position: Position, seat: number, reading: PhotoReading): Position {
  const others = position.players.filter((_, i) => i !== seat)
  const elsewhere = new Set([
    ...position.table.flat(),
    ...others.flatMap((player) => [
      ...player.cards,
      ...player.reserved.map(({ card }) => card),
    ]),
  ])
  const before = position.players[seat]
  const seen = idsOf(reading, 'card').filter((id) => !elsewhere.has(id))
  const faceUp = before.reserved.filter(({ card }) => card !== null && seen.includes(card))
  const backs = reading.parts
    .filter((part) => part.kind === 'back')
    .map((part) => ({ tier: part.id, card: null, hidden: true }))
  const taken = others.flatMap((player) => player.nobles)
  const nobles = idsOf(reading, 'noble').filter((id) => !taken.includes(id))
  const player: PlayerPosition = {
    tokens: tokensIn(reading),
    cards: seen.filter((id) => !faceUp.some(({ card }) => card === id)),
    reserved: [...faceUp, ...backs].slice(0, MAX_RESERVED),
    nobles,
  }
  return {
    ...position,
    nobles: position.nobles.filter((id) => !nobles.includes(id)),
    players: position.players.map((old, i) => (i === seat ? player : old)),
  }
}

export interface BankDifference {
  token: number
  seen: number
  expected: number
}

/**
 * Colors whose tokens in the photo do not match what the players leave in the bank.
 * A photo without any tokens does not show the bank, so there is nothing to compare.
 */
export function bankDifferences(position: Position, seen: number[]): BankDifference[] {
  if (seen.every((count) => count === 0)) return []
  return bankOf(position).flatMap((expected, token) =>
    seen[token] === expected ? [] : [{ token, seen: seen[token], expected }],
  )
}

/** Short words written on the photo next to a recognised part. */
export function labelOf(part: PhotoPart, catalog: Catalog): string {
  switch (part.kind) {
    case 'token':
      return String(part.count)
    case 'card':
      return catalog.cards[part.id].cost.filter((count) => count > 0).join(' ')
    case 'noble':
      return catalog.nobles[part.id].requirement.filter((count) => count > 0).join(' ')
    case 'back':
      return '•'.repeat(part.id)
  }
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
