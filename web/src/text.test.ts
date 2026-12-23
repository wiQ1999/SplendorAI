import { expect, test } from 'vitest'
import { ApiError } from './api'
import { startError, text } from './text'

test('a limited visitor learns when to come back', () => {
  const limited = (wait: number) => startError(new ApiError(429, 'too_many_games', wait))
  expect(limited(5)).toBe(text.tooManyGames(1))
  expect(limited(61)).toBe(text.tooManyGames(2))
  expect(text.tooManyGames(1)).toContain('1 minute.')
  expect(text.tooManyGames(2)).toContain('2 minutes.')
})

test('other reasons keep their messages', () => {
  expect(startError(new TypeError('failed to fetch'))).toBe(text.connectionLost)
  expect(startError(new ApiError(422, 'unknown'))).toBe(text.otherPositionError)
})
