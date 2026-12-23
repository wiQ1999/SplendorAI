import {
  ApiError,
  type Card,
  type Catalog,
  type CoveredCard,
  type Effect,
  type GameState,
  type Hint,
  type LogEntry,
  type MapPart,
  type Plan,
  type SeatKind,
} from './api'
import { LETTERS } from './gems'
import type { Mistake } from './mistakes'
import { type CardNote, valueParts } from './livePlan'
import type { Habit, Loss, Step } from './strategy'
import { CORRECTION, picksOf } from './moves'

/** Every visible text. To translate the app, provide another object of the type `Text`. */
const english = {
  title: 'Splendor',
  tokens: ['diamond', 'sapphire', 'emerald', 'ruby', 'onyx', 'gold'],
  kinds: {
    human: 'Human',
    random: 'Random bot (very easy)',
    greedy: 'Greedy bot (easy)',
    evolved: 'Evolved bot (medium)',
    trees: 'Trees bot (hard)',
    imitation: 'Imitation bot (medium)',
    ppo: 'PPO bot (hard)',
    mcts: 'MCTS bot (hard)',
    alphazero_instinct: 'AlphaZero, instinct only (hard)',
    alphazero_quick: 'AlphaZero, quick look (very hard)',
    alphazero: 'AlphaZero (expert)',
    alphazero_deep: 'AlphaZero, long thinking (expert)',
  } satisfies Record<SeatKind, string>,
  kindNames: {
    human: 'Player',
    random: 'Random',
    greedy: 'Greedy',
    evolved: 'Evolved',
    trees: 'Trees',
    imitation: 'Imitation',
    ppo: 'PPO',
    mcts: 'MCTS',
    alphazero_instinct: 'AlphaZero instinct',
    alphazero_quick: 'AlphaZero quick',
    alphazero: 'AlphaZero',
    alphazero_deep: 'AlphaZero deep',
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

  followTable: 'Follow a physical game',
  followTableHint: 'Enter what happens on a real table and get suggestions on your turn.',
  playerNumber: (seat: number) => `Player ${seat}`,
  tableTitle: 'Your table',
  tableOrder: 'In order of play, starting with the first player.',
  thisIsMe: 'Me',
  addNobles: (count: number) => `Add ${count} ${count === 1 ? 'noble' : 'nobles'}`,
  chooseNobles: (count: number) => `Choose ${count} nobles`,
  sparedNobles: (count: number) =>
    `There ${count === 1 ? 'is 1 noble' : `are ${count} nobles`} too many. Take ${count === 1 ? 'it' : 'them'} off the table as well.`,
  emptySlots: (count: number) =>
    `${count} ${count === 1 ? 'slot is' : 'slots are'} empty. Leave one empty only if its deck has run out.`,
  chooseCard: (tier: number, slot: number) => `Level ${tier}, card ${slot}`,
  clearSlot: 'Clear slot',
  alreadyStarted: 'The game has already started',
  whoseTurn: 'Whose turn',
  roundNumber: 'Round',
  leftInBank: 'Left in the bank',
  fewer: (token: string) => `One ${token} token fewer`,
  more: (token: string) => `One ${token} token more`,
  ownedCardsCount: (count: number) => `Bought cards: ${count}`,
  addCard: '+ Card',
  addUnknown: (tier: number) => `+ Unseen, level ${tier}`,
  remove: (item: string) => `Remove: ${item}`,
  pickOwned: (name: string) => `Cards bought by ${name}`,
  pickReserved: (name: string) => `Card reserved by ${name}`,
  receivedNobles: 'Received nobles',
  cardColor: 'Card color',
  done: 'Done',
  close: 'Close',
  startTable: 'Start following',
  correct: 'Correct',
  correctTitle: 'Correct the position',
  saveCorrection: 'Save',
  undo: 'Undo',
  enterMove: (name: string) => `Enter the move of ${name}.`,
  whichRevealed: 'Which card was revealed?',
  whichBought: (name: string) => `Which reserved card does ${name} buy?`,
  positionErrors: {
    token_limit: 'A player has more than 10 tokens.',
    token_supply: 'The players hold more tokens of one color than the game has.',
    hand_limit: 'A player has more than 3 reserved cards.',
    repeated_card: 'The same card is in two places.',
    missing_card: 'A slot is empty although its deck still has cards.',
    noble_count: 'The number of nobles does not match the number of players.',
    unearned_noble: 'A player has a noble without the cards it requires.',
  } as Record<string, string>,
  otherPositionError: 'This position is not possible.',
  tooManyGames: (minutes: number) =>
    `You have started many games in a short time. You can start another one in ${minutes} ${minutes === 1 ? 'minute' : 'minutes'}.`,

  suggest: 'Suggest moves',
  level: (tier: number) => `Level ${tier}, costs`,
  advising: (place: number | null) =>
    place === null ? 'Thinking… Cancel' : `Number ${place} in line… Cancel`,
  hints: 'Best moves',
  hintsNote:
    'The chance of winning is an estimate of the strongest bot. The points below a move are its effects, not the reasons of the bot.',
  winChance: (percent: number) => `${percent}% to win`,
  choices: {
    take: (tokens: string) => `Take ${tokens}`,
    buy: (card: string) => `Buy ${card}`,
    reserve: (card: string) => `Reserve ${card}`,
    return: (token: string) => `Return ${token}`,
    noble: 'Receive this noble',
    pass: 'Pass',
  },
  effects: {
    finishes: 'Reaches 15 points and starts the final round',
    points: (points: string) => `Gives ${points}`,
    noble: 'Brings a noble (3 points)',
    nobleProgress: (missing: number) =>
      `Then ${missing} more ${missing === 1 ? 'card' : 'cards'} for a noble`,
    unlocks: (card: string) => `Lets you afford ${card}`,
    denies: (name: string) => `Takes a card that ${name} could buy now`,
  },

  livePlan: {
    title: 'Live plan',
    help: 'Show what the plan from "How to play well" says about this table',
    steps: {
      win: 'Win:',
      block: 'Stop an opponent:',
      buy: 'Best profit:',
      reserve: 'An opponent can buy it:',
      collect: 'Collect:',
    } satisfies Record<NonNullable<Plan['next']>['step'], string>,
    goal: (card: string) => `Your goal: ${card}.`,
    waiting: 'The plan will be here on your turn.',
    noOpinion: 'The plan says nothing about this.',
    profit: (profit: number) => signed(profit),
    turns: (turns: number) =>
      turns === 0 ? 'now' : turns === 1 ? '1 turn' : `${turns} turns`,
    explanation: (note: CardNote, points: number) => {
      const parts = valueParts(note, points)
      const named: [string, number][] = [
        ['card', parts.base],
        ['points', parts.points],
        ['nobles', parts.nobles],
        ['other cards', parts.cards],
        ['owned', parts.owned],
      ]
      const listed = named.filter(([, value]) => value !== 0)
      const reasons = listed.map(([name, value]) => `${name} ${halves(value)}`).join(', ')
      return `Value ${halves(note.value)}: ${reasons}. Price ${note.price}, profit ${signed(note.profit)}.`
    },
    cardLabel: (card: string, { profit, turns, goal }: CardNote) => {
      const when = turns === 0 ? 'can be bought now' : `in ${turns} ${turns === 1 ? 'turn' : 'turns'}`
      const wanted = goal === null ? '' : goal === 1 ? ', your goal' : ', your second goal'
      return `${card}, profit ${signed(profit)}, ${when}${wanted}`
    },
  },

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

  thinking: (name: string, place: number | null) =>
    place === null ? `${name} is thinking…` : `${name} is number ${place} in line…`,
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
  scan: {
    choose: 'Scan the table from photos',
    more: 'Add more photos',
    advice:
      'Take a photo of the whole table from the side of every player, at an angle, so that stacks can be counted. Start from your own seat. Bought cards may overlap if their points and gems stay in view.',
    reading: (photo: number, count: number, place: number | null) => {
      const which = count === 1 ? 'the photo' : `photo ${photo} of ${count}`
      return place === null ? `Reading ${which}…` : `Number ${place} in line to read ${which}…`
    },
    joining: 'Putting the table together…',
    title: 'Check the table',
    views: 'Map and photos',
    map: 'Map',
    photo: (number: number) => `Photo ${number}`,
    found: (count: number, uncertain: number) =>
      uncertain === 0
        ? `Recognised: ${count}. Tap anything to correct it.`
        : `Recognised: ${count}, of which uncertain: ${uncertain}, marked with a dashed line. Tap anything to correct it.`,
    nothing: 'Nothing was recognised. Try more light or closer photos.',
    area: (number: number) => `Area ${number} belongs to`,
    owner: 'Belongs to',
    shared: 'The table',
    correct: 'This is right',
    remove: 'It is not there',
    otherCard: 'Choose another card',
    level: (tier: number) => `Level ${tier}`,
    use: 'Use this table',
    mistakes:
      'This cannot happen in a game. Correct the table, or tap what was read wrongly. Red marks show where to look.',
    mistake: {
      tooManyNobles: (count: number, expected: number) =>
        `${count} nobles are in play, but ${expected - 1} players use ${expected}. Remove ${count - expected}.`,
      tooFewNobles: (count: number, expected: number) =>
        `Only ${count} of ${expected} nobles were found.`,
      tooManyCards: (tier: number, count: number, expected: number) =>
        `Level ${tier} has ${count} cards instead of ${expected}.`,
      tooFewCards: (tier: number, count: number, expected: number) =>
        `Level ${tier} has ${count} of ${expected} cards. Add one from the deck unless it has run out.`,
      misplaced: (tier: number, row: number) =>
        `A card of level ${tier} lies in the row of level ${row}.`,
      repeated: (part: string, count: number) =>
        `${part}: found ${count} times, more than the game has.`,
      reserved: (name: string, count: number) =>
        `${name} has ${count} reserved cards. The limit is 3.`,
      tokens: (name: string, count: number) => `${name} has ${count} tokens. The limit is 10.`,
      supply: (token: string, count: number, expected: number) =>
        `${token}: ${count} tokens found, but the game has ${expected}.`,
      unearned: (name: string) => `${name} has a noble without the cards it requires.`,
      unclaimed: (name: string) =>
        `${name} has the cards for a noble that still lies on the table.`,
      unreachable: (name: string) =>
        `${name} has no bought cards, and no turns give exactly these tokens.`,
      gold: (name: string) =>
        `${name} has more gold than reserved cards, although nothing was bought.`,
    },
    bankDiffers: 'The bank in the photos does not match the tokens of the players:',
    bankDifference: (token: string, seen: number, expected: number) =>
      `${token}: ${seen} in the photos, ${expected} expected`,
    errors: {
      photo_format: 'This file cannot be opened. Choose a JPEG or PNG photo.',
      photo_size: 'The photo is too large.',
    } as Record<string, string>,
    otherError: 'The photos could not be read.',
  },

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

  strategy: {
    title: 'How to play well',
    intro:
      'A plan for every turn, what to look for at the start, and what the strongest bot does. Everything here was measured in games between bots.',
    planTitle: 'Your plan for every turn',
    planIntro:
      'Go through the list from the top and do the first thing that is possible. Turn on the live plan during a game to see it for your table.',
    plan: [
      {
        title: 'Win',
        reason: 'Buy the card that brings you to 15 points. Remember the 3 points of a noble.',
        step: 'winning',
      },
      {
        title: 'Stop an opponent who is about to win',
        reason:
          'If an opponent can reach 15 points with a card from the table, buy or reserve that card.',
        step: 'blocking',
      },
      {
        title: 'Buy the card with the highest profit',
        reason:
          'The profit is the value of the card, as in the table below, minus the tokens you pay. If every profit is below zero, do not buy yet.',
        step: 'waiting',
      },
      {
        title: 'Reserve the card you want if an opponent can buy it now',
        reason: 'Only when it has 3 or more points and there is gold in the bank.',
        step: 'reserving',
      },
      {
        title: 'Collect for the card you want',
        reason:
          'Want the card with the most value for each turn it takes. Take gems that it needs, then gems for the next best card, then colors that you do not have.',
        step: 'collecting',
      },
    ] as PlanStep[],
    planStrength: (wins: number, players: number) =>
      `A bot that only follows this plan wins ${percent(wins)} of games with ${players} players in which all others are Greedy bots. An equal bot would win ${percent(1 / players)}. AlphaZero is still much stronger.`,
    valueTitle: 'Value of a card',
    values: [
      ['Any card', '1'],
      ['Each point on it', '+1'],
      ['Each noble that still needs its color', '+2'],
      ['Each card on the table or in your hand for which you still need its color', '+½'],
      ['Each card of its color that you have', '−1'],
    ],
    valueExample:
      'Example: a sapphire card with 1 point. Two nobles and three other cards need sapphires, and you have one sapphire card. Its value is 1 + 1 + 4 + 1½ − 1 = 6½, so buy it for up to 6 tokens.',
    turnsTitle: 'How many turns a card takes',
    turns:
      'Count the gems you miss after using your cards and gold. You need at least a third of them in turns, and as many turns as you miss gems of a single color. You save one turn if you can take two at once.',
    startTitle: 'At the start',
    startIntro:
      'The plan is the same for every start. This is what the strongest bot changes. The number of players matters most, the cards on the table only a little.',
    starts: {
      2: [
        'Build cheaply for long. The winner buys about 7 cards of level 1, 4 of level 2 and only 1 or 2 of level 3.',
        'Use all ways to get points. A bot that ignores nobles wins 34% of games instead of 50%, and one that skips level 2 or level 3 about 25%.',
        'If the table shows at most one cheap card of level 2, nobles matter more: a bot that ignores them then wins only 29%.',
      ],
      3: [
        'Play a mix. The winner buys about 6 cards of level 1, 3 of level 2 and 2 of level 3.',
        'Nobles are the least important of the three ways to get points. A bot that ignores them wins 23% of games instead of 33%, one that skips level 2 wins 15%, and one that skips level 3 wins 12%.',
        'If the table shows three or four cards of level 3 that cost 7 of one color, get one or two: winners then get about one point more from level 3.',
      ],
      4: [
        'Move to expensive cards early. The winner buys only about 3 cards of level 1, 2 of level 2 and 2 or 3 of level 3. A bot that skips level 3 wins 4% of games instead of 25%.',
        'Choose a level 3 card that costs 7 of one color, and buy cheap cards of that color for it. The bot has about two of them when it buys such a card, and few of other colors.',
        'Nobles matter least here: the strongest bot still wins 23% of games instead of 25% when it ignores them. If you follow the simple plan, keep counting them, because it wins far less without them.',
      ],
    } as Record<number, string[]>,
    wishesTitle: 'Cards to look for on the table',
    wishesHint:
      'How often a card from the first table was bought or reserved within six rounds when the strongest bot played against itself. It often reserves them at once. For the simple plan that did not pay off: collect for them, and reserve only when an opponent can buy them.',
    wish: (level: number, points: number, cost: number[]) =>
      `Level ${level}, ${points === 1 ? '1 point' : `${points} points`}, costs ${costKind(cost)}`,
    share: (value: number) => percent(value),
    rulesTitle: 'What the strongest bot does',
    rulesHint:
      'To see what each habit is worth, the bot had to give it up and play at least 1000 games against itself. The line marks an equal chance to win.',
    rules: [
      {
        title: 'Reserve cards that you plan to buy',
        reason:
          'This pays off when you plan many turns ahead. A reservation secures the card and brings gold. The bot reserves in more than a quarter of its first five turns, and later buys 60–65% of the reserved cards.',
        habit: 'reserving',
      },
      {
        title: 'Start with cheap cards',
        reason:
          'The first purchase comes around round 5. It is nearly always a level 1 card with 2 or 3 players, and in 78% of cases with 4.',
        habit: 'buying-level-one',
      },
      {
        title: 'Do not buy a card just because you can',
        reason: 'Collecting tokens or reserving for a better card is often the stronger move.',
        habit: 'postponing-cards',
      },
      {
        title: 'Points can wait too',
        reason: 'Do not take every card with points at once. First check if another move brings more.',
        habit: 'postponing-points',
      },
      {
        title: 'The more players, the more expensive the cards',
        reason:
          'With 4 players, winners get 10 of their 16 points from level 3. With 2 players it is 6, and level 2 gives them slightly more. Nobles matter mostly with 2 or 3 players: 58% and 48% of winners have one, but only 11% with 4.',
      },
      {
        title: 'Do not be afraid to exceed ten tokens',
        reason: 'You return the surplus, so a turn can swap gems you do not need. With 4 players the bot returns about 4 tokens per game, with 2 about 1.',
        habit: 'overflowing',
      },
      {
        title: 'Watch what your opponents can buy',
        reason:
          'Sometimes the bot reserves a card that an opponent could buy at once. It may also want the card for itself, so this is not the value of blocking alone.',
        habit: 'denying',
      },
      {
        title: 'Cards without points help late as well',
        reason: 'The bot still buys them when it has eight cards or more.',
        habit: 'building-late',
      },
      {
        title: 'Take two gems of one color mainly with 4 players',
        reason: 'With 2 players the bot hardly ever does it, with 4 about 1.5 times per game.',
        habit: 'taking-pairs',
      },
      {
        title: 'Reserve from the deck only with 4 players',
        reason: 'With 4 players the bot does it about once per game, with 2 almost never.',
        habit: 'reserving-blind',
      },
      {
        title: 'Do not worry about repeating a color',
        reason: 'A fourth card of the same color is neither a goal nor a mistake.',
        habit: 'repeating-colors',
      },
    ] as Advice[],
    effect: ({ wins, expected, margin }: Loss) =>
      `Without it: ${percent(wins)} of wins instead of ${percent(expected)} (±${percent(margin)}).`,
    noEffect: ({ wins, expected, margin }: Loss) =>
      `No clear effect: ${percent(wins)} of wins without it, ${percent(expected)} otherwise (±${percent(margin)}).`,
    cardsTitle: 'Most valuable cards',
    cardsHint:
      'How much the chance to win grows, in the opinion of the bot, when you get the card for free after two rounds.',
    tokensTitle: 'Value of a token',
    tokensHint: 'Measured in the same way. Gold is worth about two gems.',
    level: (level: number) => `Level ${level}`,
    gain: (gain: number) => `+${(100 * gain).toFixed(1)}%`,
  },

  log: {
    took: (tokens: string) => `took ${tokens}`,
    returned: (token: string) => `returned ${token}`,
    price: (cost: string) => `Costs ${cost}`,
    bought: (card: string) => `bought ${card}`,
    reserved: (card: string) => `reserved ${card}`,
    unseenCard: (tier: number) => `an unseen level ${tier} card`,
    card: (bonus: string, points: string | null) =>
      `${/^[aeiou]/.test(bonus) ? 'an' : 'a'} ${bonus} card${points ? ` (${points})` : ''}`,
    noble: 'received a noble',
    passed: 'passed',
    corrected: 'Position corrected',
    separator: ', ',
  },
}

/** A step of the plan, which can be left out to see how much it is worth. */
interface PlanStep {
  title: string
  reason: string
  step: Step
}

/** The cost without colors, for example "4 + 2 + 1". */
const costKind = (cost: number[]) =>
  cost.length === 1 ? `${cost[0]} of one color` : `${cost.join(' + ')} of different colors`

/** A piece of advice, with the habit of the bot that shows how much it is worth. */
interface Advice {
  title: string
  reason: string
  habit?: Habit
}

/** A number of halves, for example "−1½". */
function halves(value: number): string {
  const size = Math.abs(value)
  const whole = Math.floor(size)
  const digits = size === whole ? `${whole}` : `${whole || ''}½`
  return value < 0 ? `−${digits}` : digits
}

const signed = (value: number) => (value > 0 ? `+${halves(value)}` : halves(value))

const percent = (share: number) => `${Math.round(100 * share)}%`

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
  const visit = entry.noble === null ? [] : [text.log.noble]
  return [describeAction(entry, catalog), ...visit].filter(Boolean).join(text.log.separator)
}

/** The move without the noble that followed it. */
export function describeAction({ move, card }: LogEntry, catalog: Catalog): string {
  const [action, target = ''] = move.split(' ')
  const letters = (letter: string) => tokenName(LETTERS.indexOf(letter))
  switch (action) {
    case 'take':
      return text.log.took(describeCounts(picksOf(`take ${target}`)))
    case 'return':
      return text.log.returned(letters(target))
    case 'buy':
      return text.log.bought(describeTaken(card, target, catalog))
    case 'reserve':
      return text.log.reserved(describeTaken(card, target, catalog))
    case 'pass':
      return text.log.passed
    case CORRECTION:
      return text.log.corrected
    default:
      return ''
  }
}

function describeTaken(id: number | null, target: string, catalog: Catalog): string {
  if (id === null) return text.log.unseenCard(Number(target[0]))
  const { bonus, points } = catalog.cards[id]
  return text.log.card(tokenName(bonus), points > 0 ? text.points(points) : null)
}

export function describeCard(card: Card | CoveredCard, withCost = true): string {
  const name = tokenName(card.bonus)
  const points = text.points(card.points)
  return withCost && 'cost' in card
    ? text.card(name, points, describeCounts(card.cost))
    : text.cardName(name, points)
}

export function describePart({ kind, id, count }: MapPart, catalog: Catalog): string {
  switch (kind) {
    case 'card':
    case 'covered':
      return describeCard(catalog.cards[id], kind === 'card')
    case 'back':
      return text.hiddenCard(id)
    case 'noble': {
      const { points, requirement } = catalog.nobles[id]
      return text.noble(text.points(points), describeCounts(requirement))
    }
    case 'token':
      return text.tokensOf(tokenName(id), count)
  }
}

export function describeResult(game: GameState): string {
  if (game.phase === 'stalemate') return text.stalemate
  const winners = game.players.filter((_, seat) => (game.rewards?.[seat] ?? 0) > 0)
  const names = winners.map((player) => player.name).join(', ')
  const headline = winners.length === 1 ? text.wins(names) : text.sharedWin(names)
  return `${headline} ${text.winnerScore(text.points(winners[0].points))}`
}

export function positionError(code: string): string {
  return text.positionErrors[code] ?? text.otherPositionError
}

/** Why a game or a table could not be started. */
export function startError(reason: unknown): string {
  if (!(reason instanceof ApiError)) return text.connectionLost
  if (reason.status === 429) return text.tooManyGames(Math.max(1, Math.ceil(reason.wait / 60)))
  return positionError(reason.detail)
}

export function describeMistake(
  mistake: Mistake,
  parts: MapPart[],
  nameOf: (area: number) => string,
  catalog: Catalog,
): string {
  const { mistake: words } = text.scan
  switch (mistake.kind) {
    case 'nobles': {
      const { count, expected } = mistake
      return (count > expected ? words.tooManyNobles : words.tooFewNobles)(count, expected)
    }
    case 'row': {
      const { tier, count, expected } = mistake
      return (count > expected ? words.tooManyCards : words.tooFewCards)(tier, count, expected)
    }
    case 'misplaced':
      return words.misplaced(mistake.tier, mistake.row)
    case 'repeated':
      return words.repeated(
        describePart(parts[mistake.parts[0]], catalog),
        mistake.parts.length,
      )
    case 'supply':
      return words.supply(tokenName(mistake.token), mistake.count, mistake.expected)
    case 'reserved':
    case 'tokens':
      return words[mistake.kind](nameOf(mistake.area), mistake.count)
    default:
      return words[mistake.kind](nameOf(mistake.area))
  }
}

export function photoError(code: string): string {
  return text.scan.errors[code] ?? text.scan.otherError
}

export function describeChoice(
  { move, card }: Pick<Hint, 'move' | 'card'>,
  catalog: Catalog,
): string {
  const [action, target = ''] = move.split(' ')
  switch (action) {
    case 'take':
      return text.choices.take(describeCounts(picksOf(move)))
    case 'buy':
      return text.choices.buy(describeTaken(card, target, catalog))
    case 'reserve':
      return text.choices.reserve(describeTaken(card, target, catalog))
    case 'return':
      return text.choices.return(tokenName(LETTERS.indexOf(target)))
    case 'noble':
      return text.choices.noble
    default:
      return text.choices.pass
  }
}

export function describeEffect(effect: Effect, game: GameState, catalog: Catalog): string {
  switch (effect.kind) {
    case 'finishes':
      return text.effects.finishes
    case 'points':
      return text.effects.points(text.points(effect.amount ?? 0))
    case 'noble':
      return text.effects.noble
    case 'noble_progress':
      return text.effects.nobleProgress(effect.amount ?? 0)
    case 'unlocks':
      return text.effects.unlocks(describeTaken(effect.card, '', catalog))
    case 'denies':
      return text.effects.denies(game.players[effect.seat ?? 0].name)
  }
}
