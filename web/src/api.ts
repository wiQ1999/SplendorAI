import { follow, type TaskServer, type Ticket, type Waiting } from './tasks'

export type BotKind =
  | 'random'
  | 'greedy'
  | 'evolved'
  | 'trees'
  | 'imitation'
  | 'ppo'
  | 'mcts'
  | 'alphazero_instinct'
  | 'alphazero_quick'
  | 'alphazero'
  | 'alphazero_deep'

export type SeatKind = 'human' | BotKind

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
  /** Bots that can be chosen, because their models are present. */
  bots: BotKind[]
  /** Whether the server has the networks that read photos. */
  reads_photos: boolean
}

export type PartKind = 'card' | 'covered' | 'back' | 'noble' | 'token'

/** Clockwise from the top left corner of the thing itself. */
export type Corners = [number, number][]

/** Something recognised in a photo. */
export interface PhotoPart {
  kind: PartKind
  /**
   * Card, tier of a back, noble or color of tokens. For a covered card it is any card
   * with the same tier, bonus and points.
   */
  id: number
  /** Tokens in the stack. */
  count: number
  /** How likely a stack has 1, 2 and more tokens. */
  counts: number[]
  certainty: number
  /** In pixels of the photo. */
  corners: Corners
}

export interface PhotoReading {
  width: number
  height: number
  parts: PhotoPart[]
}

/** Something on the table, put together from all photos that show it. */
export interface MapPart {
  kind: PartKind
  id: number
  count: number
  certainty: number
  /** In millimetres, on a map seen from above. */
  corners: Corners
  /** The player who has it, in the order of turns, or nobody. */
  owner: number | null
  /** Row and column of a card on the shared table, from the lowest tier. */
  slot: [number, number] | null
  /** Where it is in each photo, if it was found there. */
  places: (Corners | null)[]
}

export interface TableMap {
  width: number
  height: number
  parts: MapPart[]
}

/** A bought card of which only the top can be seen, so its cost is unknown. */
export interface CoveredCard {
  tier: number
  bonus: number
  points: number
}

export interface Reserved {
  tier: number
  card: number | null
  /** Drawn from a deck, so opponents have not seen it. */
  hidden: boolean
}

export interface PlayerPosition {
  tokens: number[]
  cards: number[]
  covered: CoveredCard[]
  reserved: Reserved[]
  nobles: number[]
}

/** A physical table at the start of a turn. */
export interface Position {
  players: PlayerPosition[]
  table: (number | null)[][]
  nobles: number[]
  current_player: number
  round: number
}

export interface Effect {
  kind: 'finishes' | 'points' | 'noble' | 'noble_progress' | 'unlocks' | 'denies'
  amount: number | null
  card: number | null
  noble: number | null
  seat: number | null
}

export interface Hint {
  move: string
  card: number | null
  win_chance: number | null
  effects: Effect[]
}

export interface Player extends Seat, PlayerPosition {
  bonuses: number[]
  points: number
}

export interface LogEntry {
  round: number
  seat: number
  move: string
  card: number | null
  noble: number | null
}

/** What a card is worth to the viewer, by the rules of the strategy guide. */
export interface CardWorth {
  card: number
  value: number
  /** Tokens to pay. */
  price: number
  /** Turns of collecting before the viewer can buy it. */
  turns: number
  /** Cards within reach that still need its color. */
  cards: number
  /** Nobles that still need its color. */
  nobles: number
}

/** What the simple plan from the strategy guide tells the viewer. */
export interface Plan {
  /** Present only on the viewer's turn. */
  next: {
    step: 'win' | 'block' | 'buy' | 'reserve' | 'collect'
    move: string
    card: number | null
  } | null
  /** The card to collect for, and the next one. */
  wanted: number[]
  cards: CardWorth[]
}

export interface GameState {
  id: string
  /** Played on a real table and only recorded here. */
  physical: boolean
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
  can_undo: boolean
  /** Cards that could be the one waiting to be revealed. */
  reveal_options: number[]
  /** For each reserved card of the current player: what it could be, if unknown. */
  purchase_options: number[][]
  /** Present while the game lasts and somebody is the viewer. */
  plan: Plan | null
}

export class ApiError extends Error {
  readonly status: number
  readonly detail: string
  /** Seconds after which the request may succeed, if the server knows. */
  readonly wait: number

  constructor(status: number, detail: string, wait = 0) {
    super(`request failed with status ${status}: ${detail}`)
    this.status = status
    this.detail = detail
    this.wait = wait
  }
}

async function request<T>(
  path: string,
  body?: object,
  method = body ? 'POST' : 'GET',
): Promise<T> {
  const options = body
    ? {
        method,
        headers: { 'Content-Type': body instanceof Blob ? body.type : 'application/json' },
        body: body instanceof Blob ? body : JSON.stringify(body),
      }
    : { method }
  // With a cache, the browser would hold a DELETE until a GET of the same address ends.
  const response = await fetch(`/api${path}`, { ...options, cache: 'no-store' })
  if (!response.ok) {
    const { detail } = await response.json().catch(() => ({ detail: '' }))
    const wait = Number(response.headers.get('Retry-After') ?? 0)
    throw new ApiError(response.status, String(detail), wait)
  }
  return response.status === 204 ? (undefined as T) : response.json()
}

const tasks: TaskServer = {
  ask: (id) => request(`/tasks/${id}`),
  release: (id) => request(`/tasks/${id}`, undefined, 'DELETE'),
}

/** Puts a long computation in the queue of the server and waits for it. */
const compute = <T>(path: string, body: object, waiting: Waiting) =>
  follow(request<Ticket<T>>(path, body), waiting, tasks)

export const api = {
  catalog: () => request<Catalog>('/catalog'),
  createGame: (seats: Seat[]) => request<GameState>('/games', { seats }),
  game: (id: string) => request<GameState>(`/games/${encodeURIComponent(id)}`),
  createTable: (names: string[], advised: number, position: Position) =>
    request<GameState>('/tables', { names, advised, position }),
  play: (game: GameState, move: string, card?: number) =>
    request<GameState>(`/games/${game.id}/moves`, { version: game.version, move, card }),
  reveal: (game: GameState, card: number) =>
    request<GameState>(`/games/${game.id}/reveal`, { version: game.version, card }),
  undo: (game: GameState) =>
    request<GameState>(`/games/${game.id}/undo`, { version: game.version }),
  correct: (game: GameState, position: Position) =>
    request<GameState>(
      `/games/${game.id}/position`,
      { version: game.version, position },
      'PUT',
    ),
  hints: (game: GameState, waiting: Waiting) =>
    compute<{ hints: Hint[] }>(`/games/${game.id}/hints`, { version: game.version }, waiting),
  readPhoto: (photo: Blob, waiting: Waiting) => compute<PhotoReading>('/photos', photo, waiting),
  mapTable: (photos: PhotoReading[], players: number) =>
    request<TableMap>('/photos/map', { photos, players }),
  playBot: (game: GameState, waiting: Waiting) =>
    compute<GameState>(`/games/${game.id}/bot-moves`, { version: game.version }, waiting),
}
