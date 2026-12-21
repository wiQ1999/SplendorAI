import type { Card, CoveredCard, Noble } from '../api'
import { GEMS } from '../gems'
import type { CardNote } from '../livePlan'
import { describeCard, describeCounts, text } from '../text'
import { PlanNote } from './LivePlan'
import { Costs, GemIcon } from './Token'

/** The face of a card without any behavior. A covered one shows its level, not its cost. */
export function CardFace({ card }: { card: Card | CoveredCard }) {
  return (
    <>
      <span className="card-top">
        <b className="points">{card.points || ''}</b>
        <GemIcon token={card.bonus} />
      </span>
      {'cost' in card ? (
        <Costs counts={card.cost} />
      ) : (
        <span className="pips">{'•'.repeat(card.tier)}</span>
      )}
    </>
  )
}

interface CardProps {
  card: Card | CoveredCard
  /** Replaces the description of the card for screen readers. */
  label?: string
  spot?: string
  selected?: boolean
  affordable?: boolean
  /** What the live plan says about the card. */
  note?: CardNote | null
  onSelect?: () => void
}

export function CardView(props: CardProps) {
  const { card, label = describeCard(card), spot, selected, affordable, note, onSelect } = props
  const classes = ['card', GEMS[card.bonus], affordable && 'affordable'].filter(Boolean).join(' ')
  return (
    <button
      className={classes}
      data-spot={spot}
      aria-label={note ? text.livePlan.cardLabel(label, note) : label}
      aria-pressed={selected ?? false}
      disabled={!onSelect}
      onClick={onSelect}
    >
      <CardFace card={card} />
      {note && <PlanNote note={note} />}
    </button>
  )
}

interface NobleProps {
  noble: Noble
  spot?: string
  selected?: boolean
  onSelect?: () => void
}

export function NobleView({ noble, spot, selected, onSelect }: NobleProps) {
  const label = text.noble(text.points(noble.points), describeCounts(noble.requirement))
  return (
    <button
      className="noble"
      data-spot={spot}
      aria-label={label}
      aria-pressed={selected ?? false}
      disabled={!onSelect}
      onClick={onSelect}
    >
      <b className="points">{noble.points}</b>
      <span className="costs">
        {noble.requirement.map(
          (count, gem) =>
            count > 0 && (
              <b key={gem} className={`stack ${GEMS[gem]}`}>
                {count}
              </b>
            ),
        )}
      </span>
    </button>
  )
}
