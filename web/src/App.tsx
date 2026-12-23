import { useCallback, useEffect, useState } from 'react'
import { ApiError, api, type Catalog, type GameState, type Seat } from './api'
import { GameScreen } from './components/GameScreen'
import { RulesScreen } from './components/RulesScreen'
import { SetupScreen } from './components/SetupScreen'
import { StrategyScreen } from './components/StrategyScreen'
import { type Table, TableEditor } from './components/TableEditor'
import { emptyPosition } from './position'
import { startError, text } from './text'

const RULES = 'rules'
const STRATEGY = 'strategy'
const NEW_TABLE = 'table'
const SCREENS = [RULES, STRATEGY, NEW_TABLE]

const newTable = (): Table => ({
  names: [text.you, ...[2, 3, 4].map(text.playerNumber)],
  advised: 0,
  position: emptyPosition(2),
})

/** The address names a screen or a game, so a reload or another device opens the same one. */
const pageFromAddress = () => location.hash.slice(1)

export function App() {
  const [catalog, setCatalog] = useState<Catalog | null>(null)
  const [game, setGame] = useState<GameState | null>(null)
  const [page, setPage] = useState(pageFromAddress)
  const [error, setError] = useState<string | null>(null)

  const gameId = SCREENS.includes(page) ? '' : page

  const load = useCallback(() => {
    const position = gameId ? api.game(gameId) : null
    Promise.all([api.catalog(), position]).then(
      ([loadedCatalog, loadedGame]) => {
        setCatalog(loadedCatalog)
        setGame(loadedGame)
      },
      (reason) => {
        const missing = reason instanceof ApiError && reason.status === 404
        setError(missing ? text.gameNotFound : text.connectionLost)
        if (missing) location.hash = ''
      },
    )
  }, [gameId])

  useEffect(() => {
    const onHashChange = () => setPage(pageFromAddress())
    addEventListener('hashchange', onHashChange)
    return () => removeEventListener('hashchange', onHashChange)
  }, [])

  const shown = game?.id === gameId ? game : null
  const ready = catalog !== null && (gameId === '' || shown !== null)

  useEffect(() => {
    if (!ready) load()
  }, [ready, load])

  const retry = () => {
    setError(null)
    load()
  }

  const enter = (created: GameState) => {
    setGame(created)
    setPage(created.id)
    location.hash = created.id
  }

  const start = async (seats: Seat[]) => {
    setError(null)
    try {
      enter(await api.createGame(seats))
    } catch (reason) {
      const isLimited = reason instanceof ApiError && reason.status === 429
      setError(isLimited ? startError(reason) : text.connectionLost)
    }
  }

  const open = (next: string) => {
    location.hash = next
  }

  if (page === RULES) return <RulesScreen onBack={() => open('')} />
  if (!ready) {
    return (
      <main className="notice">
        <p>{error ?? text.loading}</p>
        {error && <button onClick={retry}>{text.retry}</button>}
      </main>
    )
  }
  if (page === STRATEGY) return <StrategyScreen catalog={catalog} onBack={() => open('')} />
  if (page === NEW_TABLE) {
    return (
      <TableEditor
        catalog={catalog}
        correcting={false}
        initial={newTable()}
        onSubmit={async ({ names, advised, position }) =>
          enter(await api.createTable(names, advised, position))
        }
        onCancel={() => open('')}
      />
    )
  }
  if (!shown) {
    return (
      <SetupScreen
        bots={catalog.bots}
        error={error}
        onStart={start}
        onTable={() => open(NEW_TABLE)}
        onRules={() => open(RULES)}
        onStrategy={() => open(STRATEGY)}
      />
    )
  }
  return (
    <GameScreen
      key={shown.id}
      game={shown}
      catalog={catalog}
      onChange={setGame}
      onPlayAgain={() =>
        shown.physical
          ? open(NEW_TABLE)
          : start(shown.players.map(({ name, kind }) => ({ name, kind })))
      }
      onLeave={() => open('')}
    />
  )
}
