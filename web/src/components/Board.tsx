import type { Catalog, GameState } from '../api'
import { text } from '../text'
import { CardView, NobleView } from './CardView'

/** Text after "buy" or "reserve" in a move, e.g. "1/0", "2/deck" or "hand/1". */
export type Target = string

interface Props {
  game: GameState
  catalog: Catalog
  target: Target | null
  /** Whether the person at the screen may choose an action now. */
  active: boolean
  onTarget: (target: Target) => void
  onMove: (move: string) => void
}

export function Board({ game, catalog, target, active, onTarget, onMove }: Props) {
  const isLegal = (move: string) => game.legal_moves.includes(move)

  return (
    <section className="board">
      <div className="nobles" aria-label={text.nobles} role="group">
        {game.nobles.map((id, index) => {
          if (id === null) return <span key={index} className="noble empty" />
          const move = `noble ${index}`
          const onSelect = isLegal(move) ? () => onMove(move) : undefined
          return <NobleView key={index} noble={catalog.nobles[id]} onSelect={onSelect} />
        })}
      </div>

      <div className="table" aria-label={text.cards} role="group">
        {[3, 2, 1].map((tier) => (
          <div className="row" key={tier}>
            <Deck
              tier={tier}
              size={game.deck_sizes[tier - 1]}
              selected={target === `${tier}/deck`}
              onSelect={
                active && isLegal(`reserve ${tier}/deck`)
                  ? () => onTarget(`${tier}/deck`)
                  : undefined
              }
            />
            {game.table[tier - 1].map((id, slot) => {
              if (id === null) return <span key={`empty-${slot}`} className="card empty" />
              const place = `${tier}/${slot}`
              return (
                <CardView
                  key={id}
                  card={catalog.cards[id]}
                  selected={target === place}
                  affordable={isLegal(`buy ${place}`)}
                  onSelect={active ? () => onTarget(place) : undefined}
                />
              )
            })}
          </div>
        ))}
      </div>
    </section>
  )
}

interface DeckProps {
  tier: number
  size: number
  selected: boolean
  onSelect?: () => void
}

function Deck({ tier, size, selected, onSelect }: DeckProps) {
  return (
    <button
      className="deck"
      aria-label={text.deck(tier, size)}
      aria-pressed={selected}
      disabled={!onSelect}
      onClick={onSelect}
    >
      <span className="pips">{'•'.repeat(tier)}</span>
      <b>{size}</b>
    </button>
  )
}
