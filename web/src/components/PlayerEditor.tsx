import { useState } from 'react'
import type { Catalog, PlayerPosition, Position } from '../api'
import { TOKENS } from '../gems'
import { earnedNobles, freeCards, oneOfEachLook, withBought } from '../position'
import { describeCard, text, tokenName } from '../text'
import { CardPicker } from './CardPicker'
import { CardView, NobleView } from './CardView'
import { Chip } from './Token'

const MAX_RESERVED = 3
const TIERS = [1, 2, 3]

interface Props {
  name: string
  player: PlayerPosition
  position: Position
  catalog: Catalog
  onChange: (player: PlayerPosition) => void
  /** Moves a noble between the table and the player. */
  onNoble: (noble: number) => void
}

/** Tokens, cards and nobles of one player in a game that has already started. */
export function PlayerEditor({
  name,
  player,
  position,
  catalog,
  onChange,
  onNoble,
}: Props) {
  const [adding, setAdding] = useState<'cards' | 'reserved' | null>(null)

  const changeToken = (token: number, by: number) =>
    onChange({
      ...player,
      tokens: player.tokens.map((count, i) => (i === token ? count + by : count)),
    })

  const add = (card: number) => {
    const { tier } = catalog.cards[card]
    onChange(
      adding === 'cards'
        ? withBought(player, card, catalog)
        : { ...player, reserved: [...player.reserved, { tier, card, hidden: false }] },
    )
    if (adding === 'reserved') setAdding(null)
  }

  const handFull = player.reserved.length >= MAX_RESERVED

  return (
    <section className="player-editor">
      <h3>{name}</h3>

      <div className="steppers">
        {TOKENS.map((token, index) => (
          <div key={token} className="stepper">
            <button
              aria-label={text.fewer(tokenName(index))}
              disabled={player.tokens[index] === 0}
              onClick={() => changeToken(index, -1)}
            >
              −
            </button>
            <Chip token={index} count={player.tokens[index]} />
            <button aria-label={text.more(tokenName(index))} onClick={() => changeToken(index, 1)}>
              +
            </button>
          </div>
        ))}
      </div>

      <h4>{text.ownedCardsCount(player.cards.length + player.covered.length)}</h4>
      <div className="small-cards">
        {player.cards.map((id) => (
          <CardView
            key={id}
            card={catalog.cards[id]}
            label={text.remove(describeCard(catalog.cards[id]))}
            onSelect={() =>
              onChange({ ...player, cards: player.cards.filter((other) => other !== id) })
            }
          />
        ))}
        {player.covered.map((card, index) => (
          <CardView
            key={`covered-${index}`}
            card={card}
            label={text.remove(describeCard(card))}
            onSelect={() =>
              onChange({ ...player, covered: player.covered.filter((_, i) => i !== index) })
            }
          />
        ))}
        <button className="add" onClick={() => setAdding('cards')}>
          {text.addCard}
        </button>
      </div>

      <h4>{text.hand}</h4>
      <div className="small-cards">
        {player.reserved.map((reserved, index) => {
          const remove = () =>
            onChange({ ...player, reserved: player.reserved.filter((_, i) => i !== index) })
          return reserved.card === null ? (
            <button
              key={index}
              className="card back"
              aria-label={text.remove(text.hiddenCard(reserved.tier))}
              onClick={remove}
            >
              {'•'.repeat(reserved.tier)}
            </button>
          ) : (
            <CardView
              key={index}
              card={catalog.cards[reserved.card]}
              label={text.remove(describeCard(catalog.cards[reserved.card]))}
              onSelect={remove}
            />
          )
        })}
        {!handFull && (
          <button className="add" onClick={() => setAdding('reserved')}>
            {text.addCard}
          </button>
        )}
        {!handFull &&
          TIERS.map((tier) => (
            <button
              key={tier}
              className="add"
              onClick={() =>
                onChange({
                  ...player,
                  reserved: [...player.reserved, { tier, card: null, hidden: true }],
                })
              }
            >
              {text.addUnknown(tier)}
            </button>
          ))}
      </div>

      <EarnedNobles player={player} position={position} catalog={catalog} onNoble={onNoble} />

      {adding && (
        <CardPicker
          title={adding === 'cards' ? text.pickOwned(name) : text.pickReserved(name)}
          options={
            adding === 'cards'
              ? oneOfEachLook(freeCards(position, catalog), catalog)
              : freeCards(position, catalog)
          }
          withoutCosts={adding === 'cards'}
          catalog={catalog}
          cancelLabel={text.done}
          onPick={add}
          onCancel={() => setAdding(null)}
        />
      )}
    </section>
  )
}

type EarnedProps = Pick<Props, 'player' | 'position' | 'catalog' | 'onNoble'>

function EarnedNobles({ player, position, catalog, onNoble }: EarnedProps) {
  const available = earnedNobles(player, catalog, position.nobles)
  if (available.length + player.nobles.length === 0) return null
  return (
    <>
      <h4>{text.receivedNobles}</h4>
      <div className="noble-choices">
        {[...player.nobles, ...available].map((id) => (
          <NobleView
            key={id}
            noble={catalog.nobles[id]}
            selected={player.nobles.includes(id)}
            onSelect={() => onNoble(id)}
          />
        ))}
      </div>
    </>
  )
}
