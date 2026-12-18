import type { Catalog, GameState, Hint } from '../api'
import { describeChoice, describeEffect, text } from '../text'
import { Sheet } from './Sheet'
import { Costs } from './Token'

interface Props {
  hints: Hint[]
  game: GameState
  catalog: Catalog
  onChoose: (hint: Hint) => void
  onCancel: () => void
}

export function HintSheet({ hints, game, catalog, onChoose, onCancel }: Props) {
  return (
    <Sheet title={text.hints} cancelLabel={text.close} onCancel={onCancel}>
      <ol className="hints">
        {hints.map((hint) => (
          <li key={hint.move}>
            <button onClick={() => onChoose(hint)}>
              <b>{describeChoice(hint, catalog)}</b>
              {hint.win_chance !== null && (
                <span className="chance">{text.winChance(Math.round(hint.win_chance * 100))}</span>
              )}
              {hint.card !== null && (
                <span className="selected">
                  {text.level(catalog.cards[hint.card].tier)}
                  <Costs counts={catalog.cards[hint.card].cost} />
                </span>
              )}
              {hint.effects.length > 0 && (
                <ul>
                  {hint.effects.map((effect, index) => (
                    <li key={index}>{describeEffect(effect, game, catalog)}</li>
                  ))}
                </ul>
              )}
            </button>
          </li>
        ))}
      </ol>
      <p className="hint">{text.hintsNote}</p>
    </Sheet>
  )
}
