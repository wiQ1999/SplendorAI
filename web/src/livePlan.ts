import type { CardWorth, GameState, Plan } from './api'

const SETTING = 'splendor-live-plan'

/** Whether this device shows the plan during a game. */
export const isPlanShown = () => localStorage.getItem(SETTING) === 'on'

export const rememberPlanShown = (shown: boolean) =>
  localStorage.setItem(SETTING, shown ? 'on' : 'off')

export interface CardNote extends CardWorth {
  /** What is left of the value after paying. */
  profit: number
  /** 1 for the card to collect for, 2 for the next one. */
  goal: number | null
}

/** What the plan says about a card, unless the viewer cannot buy it from there. */
export function noteOn(plan: Plan | null, card: number | null): CardNote | null {
  const worth = plan?.cards.find((found) => found.card === card)
  if (!plan || !worth) return null
  const place = plan.wanted.indexOf(worth.card)
  return { ...worth, profit: worth.value - worth.price, goal: place < 0 ? null : place + 1 }
}

/** What a color adds to or takes from the value of a card, as in the strategy guide. */
export function valueParts(note: CardNote, points: number) {
  const nobles = 2 * note.nobles
  const cards = note.cards / 2
  return { base: 1, points, nobles, cards, owned: note.value - 1 - points - nobles - cards }
}

/** The plan concerns people only, so games between bots have none. */
export const canShowPlan = (game: GameState) =>
  !game.is_over && game.players.some(({ kind }) => kind === 'human')
