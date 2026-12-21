import { type CSSProperties, useState } from 'react'
import type { Catalog } from '../api'
import { GEMS } from '../gems'
import {
  gains,
  isProven,
  type Loss,
  lossWithoutHabit,
  lossWithoutStep,
  PLAYER_COUNTS,
  type PlayerCount,
  planWins,
  wishes,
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
      <Plan players={players} />
      <Start players={players} />
      <section>
        <h2>{text.strategy.rulesTitle}</h2>
        <p className="hint">{text.strategy.rulesHint}</p>
        <ol className="advice">
          {text.strategy.rules.map(({ title, reason, habit }) => (
            <li key={title}>
              <h3>{title}</h3>
              <p>{reason}</p>
              {habit && <Effect loss={lossWithoutHabit(habit, players)} />}
            </li>
          ))}
        </ol>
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

function Plan({ players }: { players: PlayerCount }) {
  return (
    <section>
      <h2>{text.strategy.planTitle}</h2>
      <p>{text.strategy.planIntro}</p>
      <ol className="advice numbered">
        {text.strategy.plan.map(({ title, reason, step }) => (
          <li key={title}>
            <h3>{title}</h3>
            <p>{reason}</p>
            <Effect loss={lossWithoutStep(step, players)} />
          </li>
        ))}
      </ol>
      <p className="hint">{text.strategy.planStrength(planWins(players), players)}</p>
      <h3>{text.strategy.valueTitle}</h3>
      <table className="points-table">
        <tbody>
          {text.strategy.values.map(([what, points]) => (
            <tr key={what}>
              <th scope="row">{what}</th>
              <td>{points}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="hint">{text.strategy.valueExample}</p>
      <h3>{text.strategy.turnsTitle}</h3>
      <p>{text.strategy.turns}</p>
    </section>
  )
}

function Start({ players }: { players: PlayerCount }) {
  return (
    <section>
      <h2>{text.strategy.startTitle}</h2>
      <p>{text.strategy.startIntro}</p>
      <ul>
        {text.strategy.starts[players].map((advice) => (
          <li key={advice}>{advice}</li>
        ))}
      </ul>
      <h3>{text.strategy.wishesTitle}</h3>
      <p className="hint">{text.strategy.wishesHint}</p>
      <table className="points-table">
        <tbody>
          {wishes(players).map(({ level, points, cost, taken }) => (
            <tr key={`${level} ${points} ${cost}`}>
              <th scope="row">{text.strategy.wish(level, points, cost)}</th>
              <td>{text.strategy.share(taken)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}

/** Wins after giving something up, next to a line that marks the wins otherwise. */
function Effect({ loss }: { loss: Loss }) {
  return (
    <div className="effect">
      <span className="track" style={share(loss.expected)}>
        <span className="bar" style={share(loss.wins)} />
      </span>
      <span>{isProven(loss) ? text.strategy.effect(loss) : text.strategy.noEffect(loss)}</span>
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
