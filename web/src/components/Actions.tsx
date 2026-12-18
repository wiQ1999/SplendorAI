import type { Catalog, GameState } from '../api'
import { MAX_TOKENS } from '../gems'
import { type Picks, type Target, takeMove } from '../moves'
import { describeCard, describeResult, text } from '../text'
import { Costs } from './Token'

interface Props {
  game: GameState
  catalog: Catalog
  picks: Picks
  target: Target | null
  active: boolean
  onMove: (move: string) => void
  onCancel: () => void
  onPlayAgain: () => void
}

/** Tells the current player what to do and confirms the selected move. */
export function Actions(props: Props) {
  const { game, catalog, picks, target, active, onMove, onCancel, onPlayAgain } = props
  const current = game.players[game.current_player]
  const isLegal = (move: string) => game.legal_moves.includes(move)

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

  if (target !== null) {
    const actionable = active && (target.seat === null || target.seat === game.current_player)
    const fromDeck = target.card === null
    const canBuy = isLegal(`buy ${target.place}`)
    const card = target.card === null ? null : catalog.cards[target.card]
    return (
      <>
        <p className="selected">
          {card ? describeCard(card, false) : text.blindChoice}
          {card && <Costs counts={card.cost} />}
        </p>
        <div className="buttons">
          {actionable && !fromDeck && (
            <button
              className="primary"
              disabled={!canBuy}
              onClick={() => onMove(`buy ${target.place}`)}
            >
              {canBuy ? text.buy : text.cannotBuy}
            </button>
          )}
          {actionable && target.seat === null && confirm(text.reserve, `reserve ${target.place}`)}
          {cancel}
        </div>
      </>
    )
  }

  if (game.is_over) {
    return (
      <>
        <p>
          <b>{describeResult(game)}</b>
        </p>
        <div className="buttons">
          <button className="primary" onClick={onPlayAgain}>
            {text.playAgain}
          </button>
        </div>
      </>
    )
  }
  if (current.kind !== 'human') return <p>{text.thinking(current.name)}</p>
  if (game.phase === 'return_tokens') {
    const held = current.tokens.reduce((sum, count) => sum + count, 0)
    return <p>{text.returnTokens(current.name, held - MAX_TOKENS)}</p>
  }
  if (game.phase === 'choose_noble') return <p>{text.chooseNoble}</p>

  if (isLegal('pass')) {
    return (
      <>
        <p>{text.noAction}</p>
        <div className="buttons">{confirm(text.pass, 'pass')}</div>
      </>
    )
  }

  if (picks.some((count) => count > 0)) {
    const move = takeMove(picks)
    return (
      <>
        <p>{isLegal(move) ? text.confirmTake : text.pickMore}</p>
        <div className="buttons">
          {confirm(text.take, move)}
          {cancel}
        </div>
      </>
    )
  }

  return <p>{text.yourTurn(current.name)}</p>
}
