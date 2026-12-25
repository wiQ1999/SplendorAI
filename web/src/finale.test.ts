import { describe, expect, it } from 'vitest'
import type { GameState, Player, SeatKind } from './api'
import { onlyPerson, outcomeOf, standingsOf } from './finale'

const player = (kind: SeatKind, points: number, cards: number): Player => ({
  name: kind,
  kind,
  tokens: [0, 0, 0, 0, 0, 0],
  bonuses: [cards, 0, 0, 0, 0],
  points,
  cards: [],
  covered: [],
  reserved: [],
  nobles: [],
})

const finished = (players: Player[], rewards: number[], changes: Partial<GameState> = {}) =>
  ({
    physical: false,
    phase: 'finished',
    is_over: true,
    viewer: 0,
    players,
    rewards,
    ...changes,
  }) as GameState

describe('the end of a game', () => {
  const human = player('human', 15, 12)
  const bot = player('alphazero', 16, 14)

  it('is a win or a loss for the only person', () => {
    expect(outcomeOf(finished([human, bot], [1, 0]))).toBe('win')
    expect(outcomeOf(finished([human, bot], [0, 1]))).toBe('loss')
    expect(outcomeOf(finished([human, bot], [0.5, 0.5]))).toBe('win')
    expect(onlyPerson(finished([bot, human], [1, 0]))).toBe(1)
  })

  it('is a win when any of the people at the screen won', () => {
    expect(outcomeOf(finished([human, human, bot], [0, 1, 0]))).toBe('win')
    expect(outcomeOf(finished([human, human, bot], [0, 0, 1]))).toBe('loss')
    expect(onlyPerson(finished([human, human], [1, 0]))).toBeNull()
  })

  it('concerns only the advised player of a real table', () => {
    const table = { physical: true, viewer: 1 }
    expect(outcomeOf(finished([human, human], [1, 0], table))).toBe('loss')
    expect(outcomeOf(finished([human, human], [0, 1], table))).toBe('win')
  })

  it('is not celebrated without people, a winner or an end', () => {
    expect(outcomeOf(finished([bot, bot], [1, 0]))).toBeNull()
    expect(outcomeOf(finished([human, bot], [0.5, 0.5], { phase: 'stalemate' }))).toBeNull()
    expect(outcomeOf(finished([human, bot], [1, 0], { phase: 'action' }))).toBeNull()
  })

  it('ranks players by points, then by fewer cards', () => {
    const players = [player('human', 15, 14), player('greedy', 9, 5), player('mcts', 15, 11)]
    const standings = standingsOf(finished(players, [0, 0, 1]))
    expect(standings.map(({ seat, won }) => [seat, won])).toEqual([
      [2, true],
      [0, false],
      [1, false],
    ])
  })
})
