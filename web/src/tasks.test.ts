import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { CancelledError, follow, type Ticket } from './tasks'

const waiting = (place: number | null): Ticket<string> => ({ id: 'a', place, result: null })
const ready: Ticket<string> = { id: 'a', place: null, result: 'move' }

function setUp(...answers: (Ticket<string> | Error)[]) {
  const controller = new AbortController()
  const onPlace = vi.fn()
  const release = vi.fn(async () => {})
  const ask = vi.fn(async () => {
    const answer = answers.shift() ?? waiting(1)
    if (answer instanceof Error) throw answer
    return answer
  })
  const start = (first: Promise<Ticket<string>>) =>
    follow(first, { signal: controller.signal, onPlace }, { ask: ask as never, release })
  return { controller, onPlace, release, ask, start }
}

describe('following a task', () => {
  beforeEach(() => void vi.useFakeTimers())
  afterEach(() => void vi.useRealTimers())

  it('reports the place in the queue until the result comes', async () => {
    const { start, onPlace, release } = setUp(waiting(1), waiting(null), ready)
    await expect(start(Promise.resolve(waiting(2)))).resolves.toBe('move')
    expect(onPlace.mock.calls).toEqual([[2], [1], [null]])
    expect(release).not.toHaveBeenCalled()
  })

  it('asks nothing when the first answer brings the result', async () => {
    const { start, ask, controller, release } = setUp()
    await expect(start(Promise.resolve(ready))).resolves.toBe('move')
    controller.abort()
    expect(ask).not.toHaveBeenCalled()
    expect(release).not.toHaveBeenCalled()
  })

  it('leaves the queue when it is aborted', async () => {
    const { start, controller, onPlace, release } = setUp()
    onPlace.mockImplementation(() => controller.abort())
    await expect(start(Promise.resolve(waiting(5)))).rejects.toThrow(CancelledError)
    expect(release.mock.calls).toEqual([['a']])
  })

  it('leaves the queue also when it is aborted before it has a ticket', async () => {
    const { start, controller, onPlace, release } = setUp()
    const following = start(Promise.resolve(waiting(5)))
    controller.abort()
    await expect(following).rejects.toThrow(CancelledError)
    expect(release.mock.calls).toEqual([['a']])
    expect(onPlace).not.toHaveBeenCalled()
  })

  it('survives a short break in the connection, but not a refusal', async () => {
    const lost = new TypeError('Failed to fetch')
    const short = setUp(lost, lost, ready)
    const following = short.start(Promise.resolve(waiting(1)))
    await vi.runAllTimersAsync()
    await expect(following).resolves.toBe('move')

    const long = setUp(lost, lost, lost, lost)
    const failing = expect(long.start(Promise.resolve(waiting(1)))).rejects.toThrow(lost)
    await vi.runAllTimersAsync()
    await failing

    const refused = setUp(new Error('gone'))
    await expect(refused.start(Promise.resolve(waiting(1)))).rejects.toThrow('gone')
    expect(refused.ask).toHaveBeenCalledTimes(1)
  })
})
