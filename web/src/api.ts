export type SeatKind = 'human' | 'random' | 'greedy' | 'mcts'

export interface Seat {
  name: string
  kind: SeatKind
}

export interface Card {
  tier: number
  bonus: number
  points: number
  cost: number[]
}

export interface Noble {
  points: number
  requirement: number[]
}

export interface Catalog {
  cards: Card[]
  nobles: Noble[]
}

export interface Reserved {
  tier: number
  card: number | null
}

export interface Player extends Seat {
  tokens: number[]
  bonuses: number[]
  points: number
  cards: number[]
  reserved: Reserved[]
  nobles: number[]
}

export interface LogEntry {
  round: number
  seat: number
  move: string
  card: number | null
  noble: number | null
}

export interface GameState {
  id: string
  version: number
  phase: 'action' | 'reveal' | 'return_tokens' | 'choose_noble' | 'finished' | 'stalemate'
  round: number
  current_player: number
  is_over: boolean
  viewer: number | null
  bank: number[]
  table: (number | null)[][]
  deck_sizes: number[]
  nobles: (number | null)[]
  players: Player[]
  legal_moves: string[]
  log: LogEntry[]
  rewards: number[] | null
}

export class ApiError extends Error {
  readonly status: number

  constructor(status: number) {
    super(`request failed with status ${status}`)
    this.status = status
  }
}

async function request<T>(path: string, body?: object): Promise<T> {
  const options = body && {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }
  const response = await fetch(`/api${path}`, options)
  if (!response.ok) throw new ApiError(response.status)
  return response.json()
}

export const api = {
  catalog: () => request<Catalog>('/catalog'),
  createGame: (seats: Seat[]) => request<GameState>('/games', { seats }),
  game: (id: string) => request<GameState>(`/games/${encodeURIComponent(id)}`),
  play: (game: GameState, move: string) =>
    request<GameState>(`/games/${game.id}/moves`, { version: game.version, move }),
  playBot: (game: GameState) =>
    request<GameState>(`/games/${game.id}/bot-moves`, { version: game.version }),
}
