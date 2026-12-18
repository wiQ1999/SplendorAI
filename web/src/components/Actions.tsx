import type { GameState } from '../api'
import { MAX_TOKENS } from '../gems'
import { type Picks, takeMove } from '../moves'
import { text } from '../text'
import type { Target } from './Board'

interface Props {
  game: GameState
  picks: Picks
  target: Target | null
  active: boolean
  onMove: (move: string) => void
  onCancel: () => void
}

/** Tells the current player what to do and confirms the selected move. */
export function Actions({ game, picks, target, active, onMove, onCancel }: Props) {
  const current = game.players[game.current_player]
  const isLegal = (move: string) => game.legal_moves.includes(move)

  if (current.kind !== 'human') return <p>{text.thinking(current.name)}</p>
  if (game.phase === 'return_tokens') {
    const held = current.tokens.reduce((sum, count) => sum + count, 0)
    return <p>{text.returnTokens(held - MAX_TOKENS)}</p>
  }
  if (game.phase === 'choose_noble') return <p>{text.chooseNoble}</p>

  const confirm = (label: string, move: string) => (
    <button className="primary" disabled={!active || !isLegal(move)} onClick={() => onMove(move)}>
      {label}
    </button>
  )
  const cancel = (
    <button className="quiet" onClick={onCancel}>
      {text.cancel}
    </button>
  )

  if (isLegal('pass')) {
    return (
      <>
        <p>{text.noAction}</p>
        {confirm(text.pass, 'pass')}
      </>
    )
  }

  if (target !== null) {
    const fromDeck = target.endsWith('/deck')
    const canBuy = isLegal(`buy ${target}`)
    return (
      <>
        {!fromDeck && !canBuy && <p>{text.cannotBuy}</p>}
        <div className="buttons">
          {canBuy && confirm(text.buy, `buy ${target}`)}
          {!target.startsWith('hand/') &&
            confirm(fromDeck ? text.reserveBlind : text.reserve, `reserve ${target}`)}
          {cancel}
        </div>
      </>
    )
  }

  if (picks.some((count) => count > 0)) {
    const move = takeMove(picks)
    return (
      <>
        {!isLegal(move) && <p>{text.pickMore}</p>}
        <div className="buttons">
          {confirm(text.take, move)}
          {cancel}
        </div>
      </>
    )
  }

  return <p>{text.yourTurn(current.name)}</p>
}
