import type { Catalog, Player } from '../api'
import { GOLD, LETTERS, TOKENS } from '../gems'
import { text, tokenName } from '../text'
import type { Target } from './Board'
import { CardView } from './CardView'
import { TokenCount } from './Token'

interface Props {
  player: Player
  catalog: Catalog
  current: boolean
  /** The panel of the person at the screen. */
  own: boolean
  legalMoves: string[]
  active: boolean
  target: Target | null
  onTarget: (target: Target) => void
  onMove: (move: string) => void
}

export function PlayerPanel(props: Props) {
  const { player, catalog, current, own, legalMoves, active, target, onTarget, onMove } = props

  return (
    <section
      className={current ? 'player current' : 'player'}
      aria-label={player.name}
      aria-current={current}
    >
      <header>
        <h2>{player.name}</h2>
        {player.nobles.length > 0 && (
          <span className="noble-count">
            {text.nobles} {player.nobles.length}
          </span>
        )}
        <b className="score" aria-label={text.points(player.points)}>
          {player.points}
        </b>
      </header>

      <div className="tray">
        {TOKENS.map((name, token) => {
          const move = `return ${LETTERS[token]}`
          const returnable = own && legalMoves.includes(move)
          return (
            <Holding
              key={name}
              token={token}
              bonuses={token === GOLD ? null : player.bonuses[token]}
              tokens={player.tokens[token]}
              onReturn={returnable ? () => onMove(move) : undefined}
            />
          )
        })}
      </div>

      {player.reserved.length > 0 && (
        <div className="hand" role="group" aria-label={text.hand}>
          {player.reserved.map((reserved, index) => {
            const place = `hand/${index}`
            if (reserved.card === null) {
              return (
                <span
                  key={place}
                  className="card hidden"
                  role="img"
                  aria-label={text.hiddenCard(reserved.tier)}
                >
                  {'•'.repeat(reserved.tier)}
                </span>
              )
            }
            return (
              <CardView
                key={place}
                card={catalog.cards[reserved.card]}
                selected={own && target === place}
                affordable={own && legalMoves.includes(`buy ${place}`)}
                onSelect={own && active ? () => onTarget(place) : undefined}
              />
            )
          })}
        </div>
      )}
    </section>
  )
}

interface HoldingProps {
  token: number
  bonuses: number | null
  tokens: number
  onReturn?: () => void
}

/** Permanent bonuses (square) and tokens of one color. */
function Holding({ token, bonuses, tokens, onReturn }: HoldingProps) {
  const name = tokenName(token)
  const content = (
    <>
      {bonuses !== null && (
        <span className={bonuses > 0 ? `bonus ${TOKENS[token]}` : 'bonus none'}>{bonuses}</span>
      )}
      <TokenCount token={token} count={tokens} />
    </>
  )
  return onReturn ? (
    <button className="holding" aria-label={text.returnToken(name)} onClick={onReturn}>
      {content}
    </button>
  ) : (
    <span className="holding" role="img" aria-label={text.holding(name, bonuses ?? 0, tokens)}>
      {content}
    </span>
  )
}
