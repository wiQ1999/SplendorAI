import { useCallback, useEffect, useState } from 'react'
import { ApiError, api, type Catalog, type GameState } from '../api'
import { NO_PICKS, pickGem } from '../moves'
import { describeMove, text } from '../text'
import { Actions } from './Actions'
import { Bank } from './Bank'
import { Board, type Target } from './Board'
import { PlayerPanel } from './PlayerPanel'
import { Results } from './Results'

/** Pause before a bot moves, so that people can follow the game. */
const BOT_DELAY = 700
const HISTORY_LENGTH = 8

interface Props {
  game: GameState
  catalog: Catalog
  onChange: (game: GameState) => void
  onPlayAgain: () => void
  onLeave: () => void
}

export function GameScreen({ game, catalog, onChange, onPlayAgain, onLeave }: Props) {
  const [picks, setPicks] = useState(NO_PICKS)
  const [target, setTarget] = useState<Target | null>(null)
  const [busy, setBusy] = useState(false)
  const [offline, setOffline] = useState(false)

  const humanTurn = !game.is_over && game.players[game.current_player].kind === 'human'
  const active = humanTurn && game.phase === 'action' && !busy

  const clear = useCallback(() => {
    setPicks(NO_PICKS)
    setTarget(null)
  }, [])

  const send = useCallback(
    async (request: () => Promise<GameState>) => {
      setBusy(true)
      setOffline(false)
      try {
        onChange(await request())
      } catch (reason) {
        if (reason instanceof ApiError && reason.status === 409) {
          // Another tab or device was faster: show the position it left.
          await api.game(game.id).then(onChange, () => setOffline(true))
        } else {
          setOffline(true)
        }
      }
      setBusy(false)
      clear()
    },
    [game.id, onChange, clear],
  )

  useEffect(() => {
    if (game.is_over || humanTurn || offline) return
    const timer = setTimeout(() => void send(() => api.playBot(game)), BOT_DELAY)
    return () => clearTimeout(timer)
  }, [game, humanTurn, offline, send])

  const play = (move: string) => void send(() => api.play(game, move))

  const toggleTarget = (place: Target) => {
    setPicks(NO_PICKS)
    setTarget(place === target ? null : place)
  }

  const pick = (gem: number) => {
    setTarget(null)
    setPicks(pickGem(picks, gem, game.legal_moves))
  }

  const panel = (seat: number) => (
    <PlayerPanel
      key={seat}
      player={game.players[seat]}
      catalog={catalog}
      current={!game.is_over && seat === game.current_player}
      own={seat === game.viewer}
      legalMoves={busy ? [] : game.legal_moves}
      active={active}
      target={target}
      onTarget={toggleTarget}
      onMove={play}
    />
  )
  const others = game.players.map((_, seat) => seat).filter((seat) => seat !== game.viewer)
  const history = game.log.slice(-HISTORY_LENGTH).reverse()

  return (
    <main className="game">
      <header className="bar">
        <h1>{text.title}</h1>
        <span>{text.round(game.round + 1)}</span>
        <button className="quiet" onClick={onLeave}>
          {text.newGame}
        </button>
      </header>

      <div className="others">{others.map(panel)}</div>

      <Board
        game={game}
        catalog={catalog}
        target={target}
        active={active}
        onTarget={toggleTarget}
        onMove={play}
      />

      <div className="mine">
        <Bank counts={game.bank} picks={picks} active={active} onPick={pick} />
        {game.viewer !== null && panel(game.viewer)}
        {game.is_over ? (
          <Results game={game} onPlayAgain={onPlayAgain} onLeave={onLeave} />
        ) : (
          <div className="actions" aria-live="polite">
            {history.length > 0 && (
              <p className="last-move">
                <b>{game.players[history[0].seat].name}</b> {describeMove(history[0], catalog)}
              </p>
            )}
            {offline ? (
              <>
                <p>{text.connectionLost}</p>
                <button className="primary" onClick={() => void send(() => api.game(game.id))}>
                  {text.retry}
                </button>
              </>
            ) : (
              <Actions
                game={game}
                picks={picks}
                target={target}
                active={active}
                onMove={play}
                onCancel={clear}
              />
            )}
          </div>
        )}
      </div>

      <section className="history" aria-label={text.history}>
        <h2>{text.history}</h2>
        {history.length === 0 && <p>{text.noMoves}</p>}
        <ol>
          {history.map((entry, index) => (
            <li key={game.log.length - index}>
              <b>{game.players[entry.seat].name}</b> {describeMove(entry, catalog)}
            </li>
          ))}
        </ol>
      </section>
    </main>
  )
}
