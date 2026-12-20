import { type CSSProperties, useState } from 'react'
import type { Catalog } from '../api'
import { GEMS } from '../gems'
import {
  gains,
  type Habit,
  isProven,
  PLAYER_COUNTS,
  type PlayerCount,
  sheet,
  winsWithout,
} from '../strategy'
import { describeCard, text } from '../text'
import { CardFace } from './CardView'
import { Chip } from './Token'

const LEVELS = [3, 2, 1]
const SHOWN_CARDS = 4

const share = (value: number) => ({ '--share': value }) as CSSProperties

export function StrategyScreen({ catalog, onBack }: { catalog: Catalog; onBack: () => void }) {
  const [players, setPlayers] = useState<PlayerCount>(2)
  return (
    <main className="rules strategy">
      <h1>{text.strategy.title}</h1>
      <p>{text.strategy.intro}</p>
      <fieldset>
        <legend>{text.players}</legend>
        <div className="counts">
          {PLAYER_COUNTS.map((count) => (
            <label key={count}>
              <input
                type="radio"
                name="players"
                checked={players === count}
                onChange={() => setPlayers(count)}
              />
              {count}
            </label>
          ))}
        </div>
      </fieldset>
      <section>
        <h2>{text.strategy.rulesTitle}</h2>
        <p className="hint">{text.strategy.rulesHint}</p>
        <ol className="advice">
          {text.strategy.rules.map(({ title, reason, habit }) => (
            <li key={title}>
              <h3>{title}</h3>
              <p>{reason}</p>
              {habit && <Effect habit={habit} players={players} />}
            </li>
          ))}
        </ol>
      </section>
      <section>
        <h2>{text.strategy.sheetTitle}</h2>
        <p className="hint">{text.strategy.sheetHint}</p>
        <table className="sheet-points">
          <tbody>
            {sheet.map(([feature, points]) => (
              <tr key={feature}>
                <th scope="row">{text.strategy.sheet[feature]}</th>
                <td>{text.strategy.points(points)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <section>
        <h2>{text.strategy.cardsTitle}</h2>
        <p className="hint">{text.strategy.cardsHint}</p>
        {LEVELS.map((level) => (
          <BestCards key={level} level={level} players={players} catalog={catalog} />
        ))}
      </section>
      <section>
        <h2>{text.strategy.tokensTitle}</h2>
        <p className="hint">{text.strategy.tokensHint}</p>
        <ul className="values">
          {gains('tokens', players).map(({ index, gain }) => (
            <li key={index}>
              <Chip token={index} />
              <span>{text.strategy.gain(gain)}</span>
            </li>
          ))}
        </ul>
      </section>
      <button className="primary" onClick={onBack}>
        {text.back}
      </button>
    </main>
  )
}

/** Wins of the bot without the habit, next to a line that marks an equal chance. */
function Effect({ habit, players }: { habit: Habit; players: PlayerCount }) {
  const { wins, margin, equal } = winsWithout(habit, players)
  return (
    <div className="effect">
      <span className="track" style={share(equal)}>
        <span className="bar" style={share(wins)} />
      </span>
      <span>
        {isProven(habit, players)
          ? text.strategy.effect(wins, equal, margin)
          : text.strategy.noEffect(wins, equal, margin)}
      </span>
    </div>
  )
}

interface BestCardsProps {
  level: number
  players: PlayerCount
  catalog: Catalog
}

function BestCards({ level, players, catalog }: BestCardsProps) {
  const best = gains('cards', players).filter(({ index }) => catalog.cards[index].tier === level)
  return (
    <>
      <h3>{text.strategy.level(level)}</h3>
      <ul className="values">
        {best.slice(0, SHOWN_CARDS).map(({ index, gain }) => {
          const card = catalog.cards[index]
          return (
            <li key={index}>
              <span
                className={`card ${GEMS[card.bonus]}`}
                role="img"
                aria-label={describeCard(card)}
              >
                <CardFace card={card} />
              </span>
              <span>{text.strategy.gain(gain)}</span>
            </li>
          )
        })}
      </ul>
    </>
  )
}
