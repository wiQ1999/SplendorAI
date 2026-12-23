import type { ReactNode } from 'react'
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
  /** Place of the bot in the queue of the server, if it has to wait. */
  botPlace: number | null
  /** The previous move, while its tokens and cards are on their way. */
  announcement: string | null
  onMove: (move: string) => void
  onCancel: () => void
  onPlayAgain: () => void
  /** Buttons available whenever nothing is selected. */
  tools: ReactNode
  /** The line of the live plan, when it is turned on. */
  plan: ReactNode
}

/** Tells the current player what to do and confirms the selected move. */
export function Actions(props: Props) {
  const { game, catalog, picks, target, active, botPlace, announcement, tools, plan } = props
  const { onMove, onCancel, onPlayAgain } = props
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
        {plan}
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

  const prompt = (message: string) => (
    <>
      <p>{message}</p>
      {plan}
      <div className="buttons">{tools}</div>
    </>
  )
  const hasPicks = picks.some((count) => count > 0)
  if (announcement !== null && !hasPicks) return prompt(announcement)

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
          {tools}
        </div>
      </>
    )
  }
  if (current.kind !== 'human') return prompt(text.thinking(current.name, botPlace))
  if (game.phase === 'return_tokens') {
    const held = current.tokens.reduce((sum, count) => sum + count, 0)
    return prompt(text.returnTokens(current.name, held - MAX_TOKENS))
  }
  if (game.phase === 'choose_noble') return prompt(text.chooseNoble)

  if (isLegal('pass')) {
    return (
      <>
        <p>{text.noAction}</p>
        {plan}
        <div className="buttons">
          {confirm(text.pass, 'pass')}
          {tools}
        </div>
      </>
    )
  }

  if (hasPicks) {
    const move = takeMove(picks)
    return (
      <>
        <p>{isLegal(move) ? text.confirmTake : text.pickMore}</p>
        {plan}
        <div className="buttons">
          {confirm(text.take, move)}
          {cancel}
        </div>
      </>
    )
  }

  const advised = game.viewer === game.current_player
  return prompt(
    game.physical && !advised ? text.enterMove(current.name) : text.yourTurn(current.name),
  )
}
