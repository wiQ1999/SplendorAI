import { useCallback, useEffect, useState } from 'react'
import { ApiError, api, type Catalog, type GameState } from '../api'
import { type Flight, flightsBetween } from '../flights'
import { isSameTarget, NO_PICKS, pickGem, type Target } from '../moves'
import { text } from '../text'
import { Actions } from './Actions'
import { Bank } from './Bank'
import { Board } from './Board'
import { Flights } from './Flights'
import { History } from './History'
import { PlayerPanel } from './PlayerPanel'

/** Pause before a bot moves, long enough to see where the previous move went. */
const BOT_DELAY = 1100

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
  const [flights, setFlights] = useState<Flight[]>([])

  const humanTurn = !game.is_over && game.players[game.current_player].kind === 'human'
  const active = humanTurn && game.phase === 'action' && !busy
  const legalMoves = busy ? [] : game.legal_moves

  const clear = () => {
    setPicks(NO_PICKS)
    setTarget(null)
  }

  const send = useCallback(
    async (request: () => Promise<GameState>) => {
      setBusy(true)
      setOffline(false)
      try {
        const next = await request()
        setFlights(flightsBetween(game, next))
        onChange(next)
      } catch (reason) {
        if (reason instanceof ApiError && reason.status === 409) {
          // Another tab or device was faster: show the position it left.
          await api.game(game.id).then(onChange, () => setOffline(true))
        } else {
          setOffline(true)
        }
      }
      setBusy(false)
    },
    [game, onChange],
  )

  useEffect(() => {
    if (game.is_over || humanTurn || offline) return
    const timer = setTimeout(() => void send(() => api.playBot(game)), BOT_DELAY)
    return () => clearTimeout(timer)
  }, [game, humanTurn, offline, send])

  const play = (move: string) => {
    clear()
    void send(() => api.play(game, move))
  }

  const toggleTarget = (next: Target) => {
    setPicks(NO_PICKS)
    setTarget(isSameTarget(target, next) ? null : next)
  }

  const pick = (gem: number) => {
    setTarget(null)
    setPicks(pickGem(picks, gem, game.legal_moves))
  }

  return (
    <main className="game">
      <div className={`stage seats-${game.players.length}`}>
        <header className="bar">
          <h1>{text.title}</h1>
          <span>{text.round(game.round + 1)}</span>
          <button className="quiet" onClick={onLeave}>
            {text.newGame}
          </button>
        </header>

        <div className="players">
          {game.players.map((player, seat) => {
            const current = !game.is_over && seat === game.current_player
            return (
              <PlayerPanel
                key={seat}
                seat={seat}
                player={player}
                catalog={catalog}
                current={current}
                winner={(game.rewards?.[seat] ?? 0) > 0}
                legalMoves={current ? legalMoves : []}
                target={target}
                onTarget={toggleTarget}
                onMove={play}
              />
            )
          })}
        </div>

        <Board
          game={game}
          catalog={catalog}
          target={target}
          active={active}
          onTarget={toggleTarget}
          onMove={play}
        />
        <Bank counts={game.bank} picks={picks} active={active} onPick={pick} />

        <div className="actions" aria-live="polite">
          {offline ? (
            <>
              <p>{text.connectionLost}</p>
              <div className="buttons">
                <button className="primary" onClick={() => void send(() => api.game(game.id))}>
                  {text.retry}
                </button>
              </div>
            </>
          ) : (
            <Actions
              game={game}
              catalog={catalog}
              picks={picks}
              target={target}
              active={active}
              onMove={play}
              onCancel={clear}
              onPlayAgain={onPlayAgain}
            />
          )}
        </div>
      </div>

      <History game={game} catalog={catalog} />
      <Flights key={game.version} flights={flights} catalog={catalog} />
    </main>
  )
}
