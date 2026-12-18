import { useCallback, useEffect, useState } from 'react'
import { ApiError, api, type Catalog, type GameState, type Seat } from './api'
import { GameScreen } from './components/GameScreen'
import { SetupScreen } from './components/SetupScreen'
import { text } from './text'

/** The game id lives in the address, so a reload or another device opens the same game. */
const gameIdFromAddress = () => location.hash.slice(1)

export function App() {
  const [catalog, setCatalog] = useState<Catalog | null>(null)
  const [game, setGame] = useState<GameState | null>(null)
  const [gameId, setGameId] = useState(gameIdFromAddress)
  const [error, setError] = useState<string | null>(null)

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
    const onHashChange = () => setGameId(gameIdFromAddress())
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

  const start = async (seats: Seat[]) => {
    setError(null)
    try {
      const created = await api.createGame(seats)
      setGame(created)
      setGameId(created.id)
      location.hash = created.id
    } catch {
      setError(text.connectionLost)
    }
  }

  if (!ready) {
    return (
      <main className="notice">
        <p>{error ?? text.loading}</p>
        {error && <button onClick={retry}>{text.retry}</button>}
      </main>
    )
  }
  if (!shown) return <SetupScreen error={error} onStart={start} />
  return (
    <GameScreen
      key={shown.id}
      game={shown}
      catalog={catalog}
      onChange={setGame}
      onPlayAgain={() => start(shown.players.map(({ name, kind }) => ({ name, kind })))}
      onLeave={() => (location.hash = '')}
    />
  )
}
