import type { Catalog, LogEntry, SeatKind } from './api'
import { GEMS, LETTERS } from './gems'

/** Every visible text. To translate the app, provide another object of the type `Text`. */
const english = {
  title: 'Splendor',
  tokens: ['diamond', 'sapphire', 'emerald', 'ruby', 'onyx', 'gold'],
  kinds: {
    human: 'Human',
    random: 'Random bot (very easy)',
    greedy: 'Greedy bot (medium)',
    mcts: 'MCTS bot (strong)',
  } satisfies Record<SeatKind, string>,
  kindNames: {
    human: 'Player',
    random: 'Random',
    greedy: 'Greedy',
    mcts: 'MCTS',
  } satisfies Record<SeatKind, string>,
  you: 'You',

  players: 'Players',
  seatOrder: 'Seats play in this order.',
  seatName: (seat: number) => `Name of player ${seat}`,
  seatKind: (seat: number) => `Type of player ${seat}`,
  start: 'Start game',
  newGame: 'New game',
  playAgain: 'Play again',

  nobles: 'Nobles',
  cards: 'Cards',
  bank: 'Bank',
  round: (round: number) => `Round ${round}`,
  history: 'Last moves',
  noMoves: 'No moves yet.',
  points: (points: number) => (points === 1 ? '1 point' : `${points} points`),
  deck: (tier: number, size: number) => `Level ${tier} deck, ${size} cards left`,
  card: (bonus: string, points: string, cost: string) => `${bonus} card, ${points}, costs ${cost}`,
  noble: (points: string, requirement: string) => `Noble, ${points}, needs ${requirement}`,
  free: 'nothing',
  hiddenCard: (tier: number) => `Hidden level ${tier} card`,
  pile: (token: string, count: number) => `${token}, ${count} in the bank`,
  holding: (token: string, bonuses: number, tokens: number) =>
    `${token}: ${bonuses} bonuses, ${tokens} tokens`,
  returnToken: (token: string) => `Return ${token}`,
  hand: 'Reserved',

  thinking: (name: string) => `${name} is thinking…`,
  yourTurn: (name: string) => `${name}: pick gems or a card.`,
  pickMore: 'Pick more gems, or tap a gem again to change.',
  returnTokens: (count: number) =>
    `Return ${count} ${count === 1 ? 'token' : 'tokens'}: tap them in your tray.`,
  chooseNoble: 'Several nobles want to visit you. Tap one.',
  noAction: 'No move is possible.',
  take: 'Take',
  buy: 'Buy',
  reserve: 'Reserve',
  reserveBlind: 'Reserve unseen card',
  pass: 'Pass',
  cancel: 'Cancel',
  cannotBuy: 'Not enough tokens to buy this card.',

  wins: (name: string) => `${name} wins`,
  sharedWin: (names: string) => `Shared win: ${names}`,
  stalemate: 'Stalemate: nobody can move',
  result: (points: string, cards: number) =>
    `${points}, ${cards} ${cards === 1 ? 'card' : 'cards'}`,

  loading: 'Loading…',
  gameNotFound: 'This game no longer exists.',
  connectionLost: 'No connection to the server.',
  retry: 'Try again',

  log: {
    took: (tokens: string) => `took ${tokens}`,
    returned: (token: string) => `returned ${token}`,
    bought: (card: string) => `bought ${card}`,
    reserved: (card: string) => `reserved ${card}`,
    unseenCard: (tier: number) => `an unseen level ${tier} card`,
    card: (bonus: string, points: string | null) =>
      `${/^[aeiou]/.test(bonus) ? 'an' : 'a'} ${bonus} card${points ? ` (${points})` : ''}`,
    noble: 'received a noble',
    passed: 'passed',
    separator: ', ',
  },
}

export type Text = typeof english

export const text: Text = english

export function tokenName(token: number): string {
  return text.tokens[token]
}

export function describeCounts(counts: number[]): string {
  const parts = counts.flatMap((count, i) => (count > 0 ? [`${count} ${tokenName(i)}`] : []))
  return parts.join(text.log.separator) || text.free
}

export function describeMove(entry: LogEntry, catalog: Catalog): string {
  const [action, target = ''] = entry.move.split(' ')
  const visit = entry.noble === null ? [] : [text.log.noble]
  return [describeAction(action, target, entry.card, catalog), ...visit].filter(Boolean).join(
    text.log.separator,
  )
}

function describeAction(
  action: string,
  target: string,
  card: number | null,
  catalog: Catalog,
): string {
  const letters = (letter: string) => tokenName(LETTERS.indexOf(letter))
  switch (action) {
    case 'take':
      return text.log.took(
        describeCounts(GEMS.map((_, gem) => target.split(LETTERS[gem]).length - 1)),
      )
    case 'return':
      return text.log.returned(letters(target))
    case 'buy':
      return text.log.bought(describeCard(card, target, catalog))
    case 'reserve':
      return text.log.reserved(describeCard(card, target, catalog))
    case 'pass':
      return text.log.passed
    default:
      return ''
  }
}

function describeCard(id: number | null, target: string, catalog: Catalog): string {
  if (id === null) return text.log.unseenCard(Number(target[0]))
  const { bonus, points } = catalog.cards[id]
  return text.log.card(tokenName(bonus), points > 0 ? text.points(points) : null)
}
