import { useCallback, useEffect, useRef, useState } from 'react'
import {
  ApiError,
  api,
  type Catalog,
  type GameState,
  type Hint,
  type Player,
} from '../api'
import { type Flight, flightsBetween, heldDuringFlights } from '../flights'
import { canShowPlan, isPlanShown, rememberPlanShown } from '../livePlan'
import { isSameTarget, NO_PICKS, picksOf, pickGem, type Target } from '../moves'
import { positionOf } from '../position'
import { CancelledError } from '../tasks'
import { describeMove, text } from '../text'
import { Actions } from './Actions'
import { Bank } from './Bank'
import { Board } from './Board'
import { CardPicker } from './CardPicker'
import { Flights } from './Flights'
import { HintSheet } from './HintSheet'
import { History } from './History'
import { PlanLine } from './LivePlan'
import { PlayerPanel } from './PlayerPanel'
import { TableEditor } from './TableEditor'

/** Pause before a bot moves, counted from the end of the previous move. */
const BOT_DELAY = 400

/** A move shown on the screen while its tokens and cards are on their way. */
interface Transfer {
  flights: Flight[]
  seat: number
  players: Player[]
}

/** The position changed, or the server dropped a task that nobody asked about. */
const isOutdated = (reason: unknown) =>
  reason instanceof ApiError && (reason.status === 409 || reason.status === 410)

const prefersStillness = () => matchMedia('(prefers-reduced-motion: reduce)').matches

function transferBetween(before: GameState, after: GameState): Transfer | null {
  const flights = flightsBetween(before, after)
  if (flights.length === 0 || prefersStillness()) return null
  const { seat } = after.log[after.log.length - 1]
  return { flights, seat, players: heldDuringFlights(before, after) }
}

function announce(game: GameState, catalog: Catalog): string {
  const entry = game.log[game.log.length - 1]
  return `${game.players[entry.seat].name} ${describeMove(entry, catalog)}`
}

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
  const [transfer, setTransfer] = useState<Transfer | null>(null)
  const [hints, setHints] = useState<Hint[] | null>(null)
  /** Place of a bot in the queue of the server, if it has to wait. */
  const [botPlace, setBotPlace] = useState<number | null>(null)
  const [advice, setAdvice] = useState<{ place: number | null } | null>(null)
  const adviceControl = useRef<AbortController | null>(null)
  const [planShown, setPlanShown] = useState(isPlanShown)
  const [correcting, setCorrecting] = useState(false)
  /** Reserved card of the current player that is being identified. */
  const [identifying, setIdentifying] = useState<number | null>(null)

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
        setTransfer(transferBetween(game, next))
        onChange(next)
      } catch (reason) {
        if (isOutdated(reason)) {
          // Show the position left by another tab or device. A bot is then asked again.
          await api.game(game.id).then(onChange, () => setOffline(true))
        } else if (!(reason instanceof CancelledError)) {
          setOffline(true)
        }
      }
      setBotPlace(null)
      setBusy(false)
    },
    [game, onChange],
  )

  useEffect(() => {
    if (game.is_over || humanTurn || offline || transfer) return
    const control = new AbortController()
    const waiting = { signal: control.signal, onPlace: setBotPlace }
    const timer = setTimeout(() => void send(() => api.playBot(game, waiting)), BOT_DELAY)
    return () => {
      clearTimeout(timer)
      control.abort()
    }
  }, [game, humanTurn, offline, transfer, send])

  const land = useCallback(() => setTransfer(null), [])

  const stopAdvice = useCallback(() => {
    adviceControl.current?.abort()
    adviceControl.current = null
    setAdvice(null)
  }, [])

  // Hints concern one position, so they end with it, or when the person leaves.
  useEffect(() => stopAdvice, [game, stopAdvice])

  const play = (move: string, card?: number) => {
    stopAdvice()
    clear()
    setIdentifying(null)
    void send(() => api.play(game, move, card))
  }

  const undo = () => {
    stopAdvice()
    clear()
    void send(() => api.undo(game))
  }

  const advise = async () => {
    const control = new AbortController()
    adviceControl.current = control
    setAdvice({ place: null })
    const onPlace = (place: number | null) => setAdvice({ place })
    try {
      setHints((await api.hints(game, { signal: control.signal, onPlace })).hints)
    } catch (reason) {
      if (reason instanceof CancelledError) return
      if (isOutdated(reason)) void send(() => api.game(game.id))
      else setOffline(true)
    }
    setAdvice(null)
  }

  /** Marks the suggested move on the board, or plays it when there is nothing to mark. */
  const follow = ({ move, card }: Pick<Hint, 'move' | 'card'>) => {
    setHints(null)
    clear()
    const [action, place = ''] = move.split(' ')
    if (action === 'take') setPicks(picksOf(move))
    else if (action === 'buy' || action === 'reserve') {
      setTarget({ place, card, seat: place.startsWith('hand/') ? game.current_player : null })
    } else play(move)
  }

  const togglePlan = () => {
    rememberPlanShown(!planShown)
    setPlanShown(!planShown)
  }

  const toggleTarget = (next: Target) => {
    setPicks(NO_PICKS)
    setTarget(isSameTarget(target, next) ? null : next)
  }

  const pick = (gem: number) => {
    setTarget(null)
    setPicks(pickGem(picks, gem, game.legal_moves))
  }

  if (correcting) {
    return (
      <TableEditor
        catalog={catalog}
        correcting
        initial={{
          names: game.players.map((player) => player.name),
          advised: game.viewer ?? 0,
          position: positionOf(game),
        }}
        onSubmit={async ({ position }) => {
          onChange(await api.correct(game, position))
          clear()
          setTransfer(null)
          setCorrecting(false)
        }}
        onCancel={() => setCorrecting(false)}
      />
    )
  }

  const mayAsk = humanTurn && game.viewer === game.current_player && game.phase !== 'reveal'
  const planOn = planShown && canShowPlan(game)
  const tools = (
    <>
      {mayAsk && (
        <button className="quiet" disabled={busy} onClick={advice ? stopAdvice : advise}>
          {advice ? text.advising(advice.place) : text.suggest}
        </button>
      )}
      {game.physical && (
        <button className="quiet" disabled={busy || !game.can_undo} onClick={undo}>
          {text.undo}
        </button>
      )}
      {canShowPlan(game) && (
        <button
          className="quiet switch"
          role="switch"
          aria-checked={planShown}
          title={text.livePlan.help}
          onClick={togglePlan}
        >
          {text.livePlan.title}
        </button>
      )}
    </>
  )

  return (
    <main className="game">
      <div className={`stage seats-${game.players.length}`}>
        <header className="bar">
          <h1>{text.title}</h1>
          <span>{text.round(game.round + 1)}</span>
          {game.physical && (
            <button className="quiet" onClick={() => setCorrecting(true)}>
              {text.correct}
            </button>
          )}
          <button className="quiet" onClick={onLeave}>
            {text.newGame}
          </button>
        </header>

        <div className="players">
          {(transfer ?? game).players.map((player, seat) => {
            const current = !transfer && !game.is_over && seat === game.current_player
            return (
              <PlayerPanel
                key={seat}
                seat={seat}
                player={player}
                catalog={catalog}
                current={current}
                moving={seat === transfer?.seat}
                winner={!transfer && (game.rewards?.[seat] ?? 0) > 0}
                legalMoves={current ? legalMoves : []}
                plan={planOn && seat === game.viewer ? game.plan : null}
                target={target}
                canIdentify={(index) =>
                  current && active && (game.purchase_options[index]?.length ?? 0) > 0
                }
                onIdentify={setIdentifying}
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
          plan={planOn ? game.plan : null}
          active={active}
          onTarget={toggleTarget}
          onMove={play}
        />
        <Bank counts={game.bank} picks={picks} active={active} onPick={pick} />

        <div className={planOn ? 'actions with-plan' : 'actions'} aria-live="polite">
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
              botPlace={botPlace}
              announcement={transfer && announce(game, catalog)}
              onMove={play}
              onCancel={clear}
              onPlayAgain={onPlayAgain}
              tools={tools}
              plan={
                planOn && (
                  <PlanLine
                    game={game}
                    catalog={catalog}
                    target={target}
                    busy={busy}
                    onFollow={follow}
                  />
                )
              }
            />
          )}
        </div>
      </div>

      <History game={game} catalog={catalog} />
      {transfer && (
        <Flights
          key={game.version}
          flights={transfer.flights}
          catalog={catalog}
          onLanded={land}
        />
      )}

      {game.reveal_options.length > 0 && (
        <CardPicker
          key={game.version}
          title={text.whichRevealed}
          options={game.reveal_options}
          catalog={catalog}
          delayed
          cancelLabel={text.undo}
          onPick={(card) => void send(() => api.reveal(game, card))}
          onCancel={undo}
        />
      )}
      {identifying !== null && (
        <CardPicker
          title={text.whichBought(game.players[game.current_player].name)}
          options={game.purchase_options[identifying]}
          catalog={catalog}
          onPick={(card) => play(`buy hand/${identifying}`, card)}
          onCancel={() => setIdentifying(null)}
        />
      )}
      {hints && (
        <HintSheet
          hints={hints}
          game={game}
          catalog={catalog}
          onChoose={follow}
          onCancel={() => setHints(null)}
        />
      )}
    </main>
  )
}
