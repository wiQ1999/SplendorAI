import { useState } from 'react'
import type { Catalog } from '../api'
import { GEMS } from '../gems'
import { text, tokenName } from '../text'
import { CardView } from './CardView'
import { Sheet } from './Sheet'
import { GemIcon } from './Token'

interface Props {
  title: string
  /** Cards that can be chosen. */
  options: number[]
  catalog: Catalog
  /** Leaves out the costs, when only the top of the card matters. */
  withoutCosts?: boolean
  delayed?: boolean
  cancelLabel?: string
  onPick: (card: number) => void
  onCancel: () => void
}

/** Finds one of many cards in two taps: first its color, then the card. */
export function CardPicker({ options, catalog, withoutCosts, onPick, ...sheet }: Props) {
  const countOf = (gem: number) =>
    options.filter((id) => catalog.cards[id].bonus === gem).length
  const [chosen, setChosen] = useState<number | null>(null)
  const gem = chosen ?? GEMS.findIndex((_, index) => countOf(index) > 0)
  const cards = options.filter((id) => catalog.cards[id].bonus === gem)

  const cardOf = (id: number) => {
    const { tier, bonus, points, cost } = catalog.cards[id]
    return withoutCosts ? { tier, bonus, points } : { tier, bonus, points, cost }
  }

  return (
    <Sheet {...sheet}>
      <div className="tabs" role="group" aria-label={text.cardColor}>
        {GEMS.map((name, index) => (
          <button
            key={name}
            className={`tab ${name}`}
            aria-label={text.cardsOf(tokenName(index), countOf(index))}
            aria-pressed={index === gem}
            disabled={countOf(index) === 0}
            onClick={() => setChosen(index)}
          >
            <GemIcon token={index} />
          </button>
        ))}
      </div>
      <div className="picker">
        {cards.map((id) => (
          <CardView key={id} card={cardOf(id)} onSelect={() => onPick(id)} />
        ))}
      </div>
    </Sheet>
  )
}
