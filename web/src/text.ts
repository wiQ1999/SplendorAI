import type { Card, Catalog, GameState, LogEntry, SeatKind } from './api'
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
  howToPlay: 'How to play',
  back: 'Back',

  nobles: 'Nobles',
  cards: 'Cards',
  bank: 'Bank',
  round: (round: number) => `Round ${round}`,
  history: 'History',
  noMoves: 'No moves yet.',
  points: (points: number) => (points === 1 ? '1 point' : `${points} points`),
  deck: (tier: number, size: number) => `Level ${tier} deck, ${size} cards left`,
  card: (bonus: string, points: string, cost: string) => `${bonus} card, ${points}, costs ${cost}`,
  cardName: (bonus: string, points: string) =>
    `${bonus[0].toUpperCase()}${bonus.slice(1)} card, ${points}`,
  noble: (points: string, requirement: string) => `Noble, ${points}, needs ${requirement}`,
  free: 'nothing',
  hiddenCard: (tier: number) => `Hidden level ${tier} card`,
  pile: (token: string, count: number) => `${token}, ${count} in the bank`,
  cardsOf: (gem: string, count: number) => `${gem} cards: ${count}`,
  tokensOf: (token: string, count: number) => `${token} tokens: ${count}`,
  ownedCards: 'Cards',
  ownedTokens: 'Tokens',
  nobleCount: (count: number) => (count === 1 ? '1 noble' : `${count} nobles`),
  returnToken: (token: string) => `Return ${token}`,
  hand: 'Reserved',

  thinking: (name: string) => `${name} is thinking…`,
  yourTurn: (name: string) => `${name}: pick gems or a card.`,
  pickMore: 'Pick more gems, or tap one again to change.',
  confirmTake: 'Take the marked gems?',
  returnTokens: (name: string, count: number) =>
    `${name}: tap ${count} of your tokens to return ${count === 1 ? 'it' : 'them'}.`,
  chooseNoble: 'Several nobles want to visit you. Tap one.',
  noAction: 'No move is possible.',
  take: 'Take',
  buy: 'Buy',
  reserve: 'Reserve',
  blindChoice: 'The top card of the deck, seen only by you.',
  pass: 'Pass',
  cancel: 'Cancel',
  cannotBuy: 'Too expensive',

  wins: (name: string) => `${name} wins`,
  sharedWin: (names: string) => `Shared win: ${names}`,
  stalemate: 'Stalemate: nobody can move',
  winnerScore: (points: string) => `with ${points}`,

  loading: 'Loading…',
  gameNotFound: 'This game no longer exists.',
  connectionLost: 'No connection to the server.',
  retry: 'Try again',

  rules: {
    title: 'How to play Splendor',
    goal: 'Collect gems, buy cards that make later cards cheaper, and gather the most prestige points.',
    sections: [
      {
        title: 'Your turn: choose one action',
        points: [
          'Take 3 gems of different colors. If fewer colors are left in the bank, take one of each.',
          'Take 2 gems of the same color, if at least 4 of them are in the bank.',
          'Reserve a card from the table or the top card of a deck, and receive 1 gold. You can hold up to 3 reserved cards.',
          'Buy a card from the table or from your reserved cards.',
        ],
      },
      {
        title: 'Buying cards',
        points: [
          'The numbers at the bottom of a card are its price. The color at the top is its bonus.',
          'Every card you own lowers the price of later cards by 1 gem of its color, for good.',
          'Gold replaces a gem of any color.',
        ],
      },
      {
        title: 'End of your turn',
        points: [
          'You may keep at most 10 tokens, gold included. Return the rest.',
          'A noble visits you when you own the cards it asks for, and brings 3 points. Only one noble can come per turn.',
        ],
      },
      {
        title: 'End of the game',
        points: [
          'When someone reaches 15 points, the round is played to the end, so everyone has the same number of turns.',
          'The most points win. If tied, the player with fewer cards wins.',
        ],
      },
    ],
  },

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
      return text.log.bought(describeTaken(card, target, catalog))
    case 'reserve':
      return text.log.reserved(describeTaken(card, target, catalog))
    case 'pass':
      return text.log.passed
    default:
      return ''
  }
}

function describeTaken(id: number | null, target: string, catalog: Catalog): string {
  if (id === null) return text.log.unseenCard(Number(target[0]))
  const { bonus, points } = catalog.cards[id]
  return text.log.card(tokenName(bonus), points > 0 ? text.points(points) : null)
}

export function describeCard({ bonus, points, cost }: Card, withCost = true): string {
  const name = tokenName(bonus)
  return withCost
    ? text.card(name, text.points(points), describeCounts(cost))
    : text.cardName(name, text.points(points))
}

export function describeResult(game: GameState): string {
  if (game.phase === 'stalemate') return text.stalemate
  const winners = game.players.filter((_, seat) => (game.rewards?.[seat] ?? 0) > 0)
  const names = winners.map((player) => player.name).join(', ')
  const headline = winners.length === 1 ? text.wins(names) : text.sharedWin(names)
  return `${headline} ${text.winnerScore(text.points(winners[0].points))}`
}
