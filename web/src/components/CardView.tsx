import type { Card, Noble } from '../api'
import { GEMS } from '../gems'
import { describeCounts, text, tokenName } from '../text'
import { Costs, TokenIcon } from './Token'

interface CardProps {
  card: Card
  selected?: boolean
  affordable?: boolean
  onSelect?: () => void
}

export function CardView({ card, selected, affordable, onSelect }: CardProps) {
  const label = text.card(
    tokenName(card.bonus),
    text.points(card.points),
    describeCounts(card.cost),
  )
  const classes = ['card', GEMS[card.bonus], affordable && 'affordable'].filter(Boolean).join(' ')
  return (
    <button
      className={classes}
      aria-label={label}
      aria-pressed={selected ?? false}
      disabled={!onSelect}
      onClick={onSelect}
    >
      <span className="card-top">
        <b className="points">{card.points || ''}</b>
        <TokenIcon token={card.bonus} />
      </span>
      <Costs counts={card.cost} />
    </button>
  )
}

interface NobleProps {
  noble: Noble
  onSelect?: () => void
}

export function NobleView({ noble, onSelect }: NobleProps) {
  const label = text.noble(text.points(noble.points), describeCounts(noble.requirement))
  return (
    <button className="noble" aria-label={label} disabled={!onSelect} onClick={onSelect}>
      <b className="points">{noble.points}</b>
      <Costs counts={noble.requirement} />
    </button>
  )
}
