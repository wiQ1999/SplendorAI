import { useState } from 'react'
import type { Catalog, MapPart } from '../api'
import { TOKENS } from '../gems'
import { oneOfEachLook } from '../position'
import { describePart, text, tokenName } from '../text'
import { CardPicker } from './CardPicker'
import { CardView, NobleView } from './CardView'
import { Sheet } from './Sheet'
import { Chip } from './Token'

const TIERS = [1, 2, 3]
const MOST_IN_STACK = 7

interface Props {
  part: MapPart
  parts: MapPart[]
  seats: number[]
  names: string[]
  catalog: Catalog
  /** Receives nothing when the part is not there at all. */
  onChange: (part: MapPart | null) => void
  onClose: () => void
}

/** Corrects what something on the map is, or whose it is. */
export function PartEditor({ part, parts, seats, names, catalog, onChange, onClose }: Props) {
  const change = (changed: Partial<MapPart>) => onChange({ ...part, ...changed, certainty: 1 })

  const confirm = () => {
    change({})
    onClose()
  }

  return (
    <Sheet title={describePart(part, catalog)} onCancel={onClose} cancelLabel={text.close}>
      <fieldset className="owner">
        <legend>{text.scan.owner}</legend>
        <div className="views">
          {[null, ...seats.keys()].map((area) => (
            <button
              key={area}
              aria-pressed={part.owner === area}
              onClick={() => part.owner !== area && change({ owner: area, slot: null })}
            >
              {area === null ? text.scan.shared : names[seats[area]]}
            </button>
          ))}
        </div>
      </fieldset>

      <Identity part={part} parts={parts} catalog={catalog} onChange={change} />

      <div className="buttons">
        <button className="quiet" onClick={() => onChange(null)}>
          {text.scan.remove}
        </button>
        <button className="primary" onClick={confirm}>
          {text.scan.correct}
        </button>
      </div>
    </Sheet>
  )
}

interface IdentityProps {
  part: MapPart
  parts: MapPart[]
  catalog: Catalog
  onChange: (changed: Partial<MapPart>) => void
}

function Identity({ part, parts, catalog, onChange }: IdentityProps) {
  switch (part.kind) {
    case 'token':
      return (
        <div className="steppers">
          {TOKENS.map((token, id) => (
            <button
              key={token}
              className="choice"
              aria-label={tokenName(id)}
              aria-pressed={part.id === id}
              onClick={() => onChange({ id })}
            >
              <Chip token={id} />
            </button>
          ))}
          <div className="count">
            <button
              aria-label={text.fewer(tokenName(part.id))}
              disabled={part.count === 1}
              onClick={() => onChange({ count: part.count - 1 })}
            >
              −
            </button>
            <output>{part.count}</output>
            <button
              aria-label={text.more(tokenName(part.id))}
              disabled={part.count === MOST_IN_STACK}
              onClick={() => onChange({ count: part.count + 1 })}
            >
              +
            </button>
          </div>
        </div>
      )
    case 'back':
      return (
        <div className="views">
          {TIERS.map((id) => (
            <button key={id} aria-pressed={part.id === id} onClick={() => onChange({ id })}>
              {text.scan.level(id)}
            </button>
          ))}
        </div>
      )
    case 'noble':
      return (
        <div className="noble-choices">
          {catalog.nobles.map((noble, id) => (
            <NobleView
              key={id}
              noble={noble}
              selected={part.id === id}
              onSelect={() => onChange({ id })}
            />
          ))}
        </div>
      )
    default:
      return <CardIdentity part={part} parts={parts} catalog={catalog} onChange={onChange} />
  }
}

/** On the shared table the cost matters; of a bought card the top is enough. */
function CardIdentity({ part, parts, catalog, onChange }: IdentityProps) {
  const [choosing, setChoosing] = useState(false)
  const isShared = part.owner === null
  const { tier, bonus, points, cost } = catalog.cards[part.id]
  const elsewhere = parts.filter((other) => other !== part && other.kind === 'card')
  const options = [...catalog.cards.keys()].filter((id) =>
    elsewhere.every((other) => other.id !== id),
  )

  return (
    <div className="small-cards">
      <CardView
        card={part.kind === 'card' ? { tier, bonus, points, cost } : { tier, bonus, points }}
        onSelect={() => setChoosing(true)}
      />
      <button className="add" onClick={() => setChoosing(true)}>
        {text.scan.otherCard}
      </button>
      {choosing && (
        <CardPicker
          title={text.scan.otherCard}
          options={isShared ? options : oneOfEachLook(options, catalog)}
          catalog={catalog}
          withoutCosts={!isShared}
          onPick={(id) => {
            onChange({ id, kind: isShared ? 'card' : 'covered' })
            setChoosing(false)
          }}
          onCancel={() => setChoosing(false)}
        />
      )}
    </div>
  )
}
