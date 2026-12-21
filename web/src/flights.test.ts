import { describe, expect, it } from 'vitest'
import type { GameState, LogEntry, Player } from './api'
import { flightsBetween, heldDuringFlights } from './flights'

const player = (change: Partial<Player> = {}): Player => ({
  name: 'A',
  kind: 'human',
  tokens: [0, 0, 0, 0, 0, 0],
  bonuses: [0, 0, 0, 0, 0],
  points: 0,
  cards: [],
  covered: [],
  reserved: [],
  nobles: [],
  ...change,
})

const state = (seat: Player, ...log: Partial<LogEntry>[]): GameState => ({
  id: 'x',
  physical: false,
  version: log.length,
  phase: 'action',
  round: 0,
  current_player: 0,
  is_over: false,
  viewer: 0,
  bank: [4, 4, 4, 4, 4, 5],
  table: [],
  deck_sizes: [],
  nobles: [7, 8, 9],
  players: [seat],
  legal_moves: [],
  log: log.map((entry) => ({ round: 0, seat: 0, move: '', card: null, noble: null, ...entry })),
  rewards: null,
  can_undo: false,
  reveal_options: [],
  purchase_options: [],
  plan: null,
})

describe('flights', () => {
  it('moves taken gems from the bank', () => {
    const flights = flightsBetween(
      state(player()),
      state(player({ tokens: [0, 2, 0, 0, 0, 0] }), { move: 'take SS' }),
    )
    const flight = { from: 'bank-1', to: 'tokens-0-1', item: { kind: 'token', token: 1 } }
    expect(flights).toEqual([flight, flight])
  })

  it('moves a bought card, its payment and a noble', () => {
    const flights = flightsBetween(
      state(player({ tokens: [1, 0, 0, 0, 0, 0] })),
      state(player({ bonuses: [0, 0, 0, 1, 0] }), { move: 'buy 2/3', card: 60, noble: 8 }),
    )
    expect(flights.map(({ from, to }) => [from, to])).toEqual([
      ['table-2/3', 'cards-0-3'],
      ['tokens-0-0', 'bank-0'],
      ['noble-1', 'nobles-0'],
    ])
  })

  it('shows only the back of a blind reservation', () => {
    const [flight] = flightsBetween(
      state(player()),
      state(player({ reserved: [{ tier: 3, card: null, hidden: true }] }), { move: 'reserve 3/deck' }),
    )
    expect(flight).toEqual({
      from: 'table-3/deck',
      to: 'hand-0-0',
      item: { kind: 'back', tier: 3 },
    })
  })

  it('counts elements only where they are while others are on their way', () => {
    const reserved = { tier: 2, card: 60, hidden: false }
    const before = state(player({ tokens: [1, 0, 0, 0, 0, 0], reserved: [reserved] }))
    const after = state(player({ bonuses: [0, 0, 0, 1, 0], points: 2, nobles: [8] }), {
      move: 'buy hand/0',
      card: 60,
    })
    expect(heldDuringFlights(before, after)).toEqual([player()])
  })

  it('ignores changes that are not a single move', () => {
    expect(flightsBetween(state(player()), state(player()))).toEqual([])
  })
})
