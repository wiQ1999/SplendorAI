/** Stands for a task in the queue of the server. */
export interface Ticket<T> {
  id: string
  /** 1 for the next task to start; null when it is being computed or ready. */
  place: number | null
  result: T | null
}

/** How a part of the app waits for a result. Aborting takes the task out of the queue. */
export interface Waiting {
  signal: AbortSignal
  onPlace: (place: number | null) => void
}

export interface TaskServer {
  ask: <T>(id: string) => Promise<Ticket<T>>
  release: (id: string) => Promise<void>
}

/** The app stopped waiting by itself, so there is nothing to report. */
export class CancelledError extends Error {}

const ATTEMPTS = 4
const PAUSE = 1000

/** Asks about a task until it is ready. The server delays its answers, so there is no pause. */
export async function follow<T>(
  ordered: Promise<Ticket<T>>,
  { signal, onPlace }: Waiting,
  server: TaskServer,
): Promise<T> {
  let id: string | null = null
  const release = () => {
    // If the message is lost, the server notices that nobody asks any more.
    if (id !== null) server.release(id).catch(() => undefined)
  }
  signal.addEventListener('abort', release)
  try {
    let ticket = await ordered
    id = ticket.id
    if (signal.aborted) release()
    while (!signal.aborted) {
      if (ticket.result !== null) return ticket.result
      onPlace(ticket.place)
      ticket = await askAgain<T>(ticket.id, signal, server)
    }
  } catch (reason) {
    if (!signal.aborted) throw reason
  } finally {
    signal.removeEventListener('abort', release)
  }
  throw new CancelledError()
}

/** Survives a short break in the connection, for example when a phone wakes up. */
async function askAgain<T>(id: string, signal: AbortSignal, server: TaskServer) {
  for (let attempt = 1; ; attempt++) {
    try {
      return await server.ask<T>(id)
    } catch (reason) {
      const isConnection = reason instanceof TypeError
      if (!isConnection || signal.aborted || attempt === ATTEMPTS) throw reason
      await new Promise((resolve) => setTimeout(resolve, PAUSE))
    }
  }
}
