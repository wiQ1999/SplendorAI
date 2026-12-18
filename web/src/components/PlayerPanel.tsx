import type { Catalog, Player } from '../api'
import { GEMS, LETTERS, TOKENS } from '../gems'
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
  winner: boolean
  /** Moves this player may make right now from the screen. */
  legalMoves: string[]
  target: Target | null
  onTarget: (target: Target) => void
  onMove: (move: string) => void
}

/** Identical for every player: owned cards above, tokens below, reserved cards beside. */
export function PlayerPanel(props: Props) {
  const { seat, player, catalog, current, winner, legalMoves, target, onTarget, onMove } = props
  const classes = ['player', current && 'current', winner && 'winner'].filter(Boolean).join(' ')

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
            return (
              <span
                key={index}
                className="card back"
                role="img"
                data-spot={spot}
                aria-label={text.hiddenCard(reserved.tier)}
              >
                {'•'.repeat(reserved.tier)}
              </span>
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
              onSelect={() => onTarget(card)}
            />
          )
        })}
      </div>
    </section>
  )
}
