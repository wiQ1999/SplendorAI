import type { Catalog, GameState, Hint } from '../api'
import { type CardNote, noteOn } from '../livePlan'
import type { Target } from '../moves'
import { describeCard, describeChoice, text } from '../text'

/** What the plan says about one card, shown on the card. */
export function PlanNote({ note }: { note: CardNote }) {
  const classes = ['plan-note', note.goal && `goal-${note.goal}`, note.profit < 0 && 'loss']
  return (
    <span className={classes.filter(Boolean).join(' ')}>
      <b>{text.livePlan.profit(note.profit)}</b>
      <span>{text.livePlan.turns(note.turns)}</span>
    </span>
  )
}

interface Props {
  game: GameState
  catalog: Catalog
  target: Target | null
  busy: boolean
  onFollow: (move: Pick<Hint, 'move' | 'card'>) => void
}

/** Explains the selected card, or tells what to do next. */
export function PlanLine({ game, catalog, target, busy, onFollow }: Props) {
  const { plan } = game
  if (!plan) return <p className="plan-line">{text.livePlan.waiting}</p>

  const note = noteOn(plan, target?.card ?? null)
  if (note) {
    const { points } = catalog.cards[note.card]
    return <p className="plan-line">{text.livePlan.explanation(note, points)}</p>
  }
  if (target) return <p className="plan-line">{text.livePlan.noOpinion}</p>

  const { next } = plan
  if (next) {
    return (
      <button className="plan-line" disabled={busy} onClick={() => onFollow(next)}>
        <b>{text.livePlan.steps[next.step]}</b> {describeChoice(next, catalog)}
      </button>
    )
  }
  const goal = noteOn(plan, plan.wanted[0] ?? null)
  if (!goal) return <p className="plan-line">{text.livePlan.noOpinion}</p>
  const card = describeCard(catalog.cards[goal.card], false)
  return <p className="plan-line">{text.livePlan.goal(card)}</p>
}
