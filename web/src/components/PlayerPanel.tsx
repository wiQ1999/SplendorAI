import type { Catalog, Plan, Player } from '../api'
import { GEMS, LETTERS, TOKENS } from '../gems'
import { noteOn } from '../livePlan'
import { isSameTarget, type Target } from '../moves'
import { text, tokenName } from '../text'
import { CardView } from './CardView'
import { CardStack, Chip } from './Token'

const HAND_SIZE = 3

interface Props {
  seat: number
  player: Player
  catalog: Catalog
  current: boolean
  /** Whether the tokens and cards of this player's last move are still on their way. */
  moving: boolean
  winner: boolean
  /** Moves this player may make right now from the screen. */
  legalMoves: string[]
  target: Target | null
  /** The live plan of this player, when it is turned on. */
  plan: Plan | null
  /** Whether an unknown reserved card can be bought once it is identified. */
  canIdentify: (index: number) => boolean
  onIdentify: (index: number) => void
  onTarget: (target: Target) => void
  onMove: (move: string) => void
}

/** Identical for every player: owned cards above, tokens below, reserved cards beside. */
export function PlayerPanel(props: Props) {
  const { seat, player, catalog, current, moving, winner, legalMoves, target, onTarget, onMove } = props
  const { plan, canIdentify, onIdentify } = props
  const classes = ['player', current && 'current', moving && 'moving', winner && 'winner']
    .filter(Boolean)
    .join(' ')

  return (
    <section className={classes} aria-label={player.name} aria-current={current}>
      <header data-spot={`nobles-${seat}`}>
        <h2>{player.name}</h2>
        {player.nobles.length > 0 && (
          <span className="noble-count" title={text.nobles}>
            {text.nobleCount(player.nobles.length)}
          </span>
        )}
        <b className="score" aria-label={text.points(player.points)}>
          {player.points}
        </b>
      </header>

      <div className="stats">
        <span className="stats-label">{text.ownedCards}</span>
        {GEMS.map((gem, index) => (
          <span
            key={gem}
            className="stat"
            role="img"
            data-spot={`cards-${seat}-${index}`}
            aria-label={text.cardsOf(tokenName(index), player.bonuses[index])}
          >
            <CardStack gem={index} count={player.bonuses[index]} />
          </span>
        ))}
        <span className="stat" />

        <span className="stats-label">{text.ownedTokens}</span>
        {TOKENS.map((token, index) => {
          const count = player.tokens[index]
          const move = `return ${LETTERS[index]}`
          const spot = `tokens-${seat}-${index}`
          return legalMoves.includes(move) ? (
            <button
              key={token}
              className="stat"
              data-spot={spot}
              aria-label={text.returnToken(tokenName(index))}
              onClick={() => onMove(move)}
            >
              <Chip token={index} count={count} />
            </button>
          ) : (
            <span
              key={token}
              className="stat"
              role="img"
              data-spot={spot}
              aria-label={text.tokensOf(tokenName(index), count)}
            >
              <Chip token={index} count={count} />
            </span>
          )
        })}
      </div>

      <div className="hand" role="group" aria-label={text.hand}>
        {Array.from({ length: HAND_SIZE }, (_, index) => {
          const reserved = player.reserved[index]
          const spot = `hand-${seat}-${index}`
          if (!reserved) return <span key={index} className="card empty" data-spot={spot} />
          const place = `hand/${index}`
          if (reserved.card === null) {
            const canBuy = canIdentify(index)
            return (
              <button
                key={index}
                className={canBuy ? 'card back affordable' : 'card back'}
                data-spot={spot}
                aria-label={text.hiddenCard(reserved.tier)}
                disabled={!canBuy}
                onClick={() => onIdentify(index)}
              >
                {'•'.repeat(reserved.tier)}
              </button>
            )
          }
          const card: Target = { place, card: reserved.card, seat }
          return (
            <CardView
              key={index}
              card={catalog.cards[reserved.card]}
              spot={spot}
              selected={isSameTarget(target, card)}
              affordable={legalMoves.includes(`buy ${place}`)}
              note={noteOn(plan, reserved.card)}
              onSelect={() => onTarget(card)}
            />
          )
        })}
      </div>
    </section>
  )
}
