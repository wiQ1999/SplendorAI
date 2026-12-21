import type { Catalog, GameState, Plan } from '../api'
import { noteOn } from '../livePlan'
import { isSameTarget, type Target } from '../moves'
import { text } from '../text'
import { CardView, NobleView } from './CardView'

const TIERS = [3, 2, 1]

interface Props {
  game: GameState
  catalog: Catalog
  target: Target | null
  /** Shown on the cards when it is turned on. */
  plan: Plan | null
  /** Whether the person at the screen may choose an action now. */
  active: boolean
  onTarget: (target: Target) => void
  onMove: (move: string) => void
}

export function Board({ game, catalog, target, plan, active, onTarget, onMove }: Props) {
  const isLegal = (move: string) => game.legal_moves.includes(move)

  return (
    <>
      <div className="nobles" aria-label={text.nobles} role="group">
        {game.nobles.map((id, index) => {
          const spot = `noble-${index}`
          if (id === null) return <span key={index} className="noble empty" data-spot={spot} />
          const move = `noble ${index}`
          const onSelect = isLegal(move) ? () => onMove(move) : undefined
          return (
            <NobleView key={index} noble={catalog.nobles[id]} spot={spot} onSelect={onSelect} />
          )
        })}
      </div>

      <div className="table" aria-label={text.cards} role="group">
        {TIERS.map((tier) => {
          const deck: Target = { place: `${tier}/deck`, card: null, seat: null }
          const canReserveBlind = active && isLegal(`reserve ${deck.place}`)
          return (
            <div className="row" key={tier}>
              <button
                className="deck"
                data-spot={`table-${deck.place}`}
                aria-label={text.deck(tier, game.deck_sizes[tier - 1])}
                aria-pressed={isSameTarget(target, deck)}
                disabled={!canReserveBlind}
                onClick={() => onTarget(deck)}
              >
                <span className="pips">{'•'.repeat(tier)}</span>
                <b>{game.deck_sizes[tier - 1]}</b>
              </button>
              {game.table[tier - 1].map((id, slot) => {
                const place = `${tier}/${slot}`
                const spot = `table-${place}`
                if (id === null) {
                  return <span key={`empty-${slot}`} className="card empty" data-spot={spot} />
                }
                const card: Target = { place, card: id, seat: null }
                return (
                  <CardView
                    key={id}
                    card={catalog.cards[id]}
                    spot={spot}
                    selected={isSameTarget(target, card)}
                    affordable={isLegal(`buy ${place}`)}
                    note={noteOn(plan, id)}
                    onSelect={active ? () => onTarget(card) : undefined}
                  />
                )
              })}
            </div>
          )
        })}
      </div>
    </>
  )
}
