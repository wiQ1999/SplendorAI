import { useState } from 'react'
import { ApiError, type Catalog, type PlayerPosition, type Position } from '../api'
import {
  bankOf,
  freeCards,
  nextEmptySlot,
  nobleCount,
  type Slot,
  withPlayerCount,
} from '../position'
import { type BankDifference, bankDifferences, bankIn, withMap } from '../photo'
import { positionError, text, tokenName } from '../text'
import { CardPicker } from './CardPicker'
import { CardView, NobleView } from './CardView'
import { PlayerEditor } from './PlayerEditor'
import { Sheet } from './Sheet'
import { TableScan } from './TableScan'
import { Chip } from './Token'

const COUNTS = [2, 3, 4]
const ROWS = [2, 1, 0]

export interface Table {
  names: string[]
  /** Seat of the person using the app. */
  advised: number
  position: Position
}

interface Props {
  catalog: Catalog
  initial: Table
  /** Corrects a running game, where players are already known. */
  correcting: boolean
  onSubmit: (table: Table) => Promise<void>
  onCancel: () => void
}

/** Describes a physical table: a fresh one, or any later position. */
export function TableEditor({ catalog, initial, correcting, onSubmit, onCancel }: Props) {
  const [table, setTable] = useState(initial)
  const [started, setStarted] = useState(correcting)
  const [slot, setSlot] = useState<Slot | null>(null)
  const [choosingNobles, setChoosingNobles] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [sending, setSending] = useState(false)
  /** Tokens in the bank, as seen in the last photos of the table. */
  const [bankInPhotos, setBankInPhotos] = useState<number[] | null>(null)

  const { names, advised, position } = table
  const count = position.players.length
  const noblesInPlay = position.players.reduce(
    (sum, player) => sum + player.nobles.length,
    position.nobles.length,
  )
  const noblesMissing = nobleCount(count) - noblesInPlay
  const emptySlots = position.table.flat().filter((id) => id === null).length
  const ready = noblesMissing === 0 && names.slice(0, count).every((name) => name.trim())

  const setPosition = (change: Partial<Position>) => {
    setError(null)
    setTable({ ...table, position: { ...position, ...change } })
  }

  const setPlayer = (seat: number, player: PlayerPosition) =>
    setPosition({ players: position.players.map((old, i) => (i === seat ? player : old)) })

  const placeCard = (place: Slot, card: number | null) => {
    const cards = position.table.map((row, i) =>
      row.map((old, j) => (i === place.row && j === place.slot ? card : old)),
    )
    setPosition({ table: cards })
    setSlot(card === null ? null : nextEmptySlot(cards, place))
  }

  const toggleNoble = (id: number) => {
    const { nobles } = position
    if (nobles.includes(id)) setPosition({ nobles: nobles.filter((other) => other !== id) })
    else if (noblesMissing > 0) setPosition({ nobles: [...nobles, id] })
  }

  const moveNoble = (seat: number, id: number) => {
    const player = position.players[seat]
    const received = player.nobles.includes(id)
    const without = (ids: number[]) => ids.filter((other) => other !== id)
    const changed = {
      ...player,
      nobles: received ? without(player.nobles) : [...player.nobles, id],
    }
    setPosition({
      nobles: received ? [...position.nobles, id] : without(position.nobles),
      players: position.players.map((old, i) => (i === seat ? changed : old)),
    })
  }

  const submit = async () => {
    setSending(true)
    setError(null)
    try {
      await onSubmit({ ...table, names: names.slice(0, count) })
    } catch (reason) {
      setError(reason instanceof ApiError ? positionError(reason.detail) : text.connectionLost)
      setSending(false)
    }
  }

  const tier = slot ? slot.row + 1 : 1
  const current = slot && position.table[slot.row][slot.slot]

  return (
    <main className="editor">
      <header>
        <h1>{correcting ? text.correctTitle : text.tableTitle}</h1>
        <button className="quiet" onClick={onCancel}>
          {correcting ? text.cancel : text.back}
        </button>
      </header>

      {!correcting && (
        <section>
          <h2>{text.players}</h2>
          <div className="counts" role="radiogroup" aria-label={text.players}>
            {COUNTS.map((value) => (
              <label key={value}>
                <input
                  type="radio"
                  name="count"
                  checked={count === value}
                  onChange={() =>
                    setTable({
                      ...table,
                      advised: Math.min(advised, value - 1),
                      position: withPlayerCount(position, value),
                    })
                  }
                />
                {value}
              </label>
            ))}
          </div>
          <p className="hint">{text.tableOrder}</p>
          <ol className="seats table-seats">
            {position.players.map((_, seat) => (
              <li key={seat}>
                <input
                  aria-label={text.seatName(seat + 1)}
                  value={names[seat]}
                  maxLength={20}
                  onChange={(event) =>
                    setTable({
                      ...table,
                      names: names.map((name, i) => (i === seat ? event.target.value : name)),
                    })
                  }
                />
                <label>
                  <input
                    type="radio"
                    name="advised"
                    checked={advised === seat}
                    onChange={() => setTable({ ...table, advised: seat })}
                  />
                  {text.thisIsMe}
                </label>
              </li>
            ))}
          </ol>
        </section>
      )}

      {catalog.reads_photos && (
        <TableScan
          key={count}
          catalog={catalog}
          names={names.slice(0, count)}
          advised={advised}
          onUse={(parts, seats) => {
            setPosition(withMap(position, parts, seats, catalog))
            setBankInPhotos(bankIn(parts))
            if (parts.some(({ owner }) => owner !== null)) setStarted(true)
          }}
        />
      )}

      <section>
        <h2>{text.nobles}</h2>
        <div className="noble-choices">
          {position.nobles.map((id) => (
            <NobleView key={id} noble={catalog.nobles[id]} onSelect={() => setChoosingNobles(true)} />
          ))}
          {noblesMissing > 0 && (
            <button className="add" onClick={() => setChoosingNobles(true)}>
              {text.addNobles(noblesMissing)}
            </button>
          )}
        </div>
        {noblesMissing < 0 && <p role="alert">{text.sparedNobles(-noblesMissing)}</p>}
      </section>

      <section>
        <h2>{text.cards}</h2>
        {emptySlots > 0 && <p className="hint">{text.emptySlots(emptySlots)}</p>}
        <div className="table">
          {ROWS.map((row) => (
            <div className="row" key={row}>
              <span className="deck">
                <span className="pips">{'•'.repeat(row + 1)}</span>
              </span>
              {position.table[row].map((id, index) =>
                id === null ? (
                  <button
                    key={index}
                    className="card empty"
                    aria-label={text.chooseCard(row + 1, index + 1)}
                    onClick={() => setSlot({ row, slot: index })}
                  >
                    +
                  </button>
                ) : (
                  <CardView
                    key={index}
                    card={catalog.cards[id]}
                    onSelect={() => setSlot({ row, slot: index })}
                  />
                ),
              )}
            </div>
          ))}
        </div>
      </section>

      {!correcting && (
        <label className="toggle">
          <input
            type="checkbox"
            checked={started}
            onChange={(event) => setStarted(event.target.checked)}
          />
          {text.alreadyStarted}
        </label>
      )}

      {started && (
        <>
          <section className="turn">
            <label>
              {text.whoseTurn}
              <select
                value={position.current_player}
                onChange={(event) => setPosition({ current_player: Number(event.target.value) })}
              >
                {position.players.map((_, seat) => (
                  <option key={seat} value={seat}>
                    {names[seat]}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {text.roundNumber}
              <input
                type="number"
                min={1}
                max={999}
                value={position.round + 1}
                onChange={(event) =>
                  setPosition({
                    round: Math.min(998, Math.max(0, Math.floor(Number(event.target.value)) - 1)),
                  })
                }
              />
            </label>
          </section>

          <section>
            <h2>{text.leftInBank}</h2>
            <div className="bank-preview">
              {bankOf(position).map((left, token) => (
                <span key={token} className={left < 0 ? 'negative' : undefined}>
                  <Chip token={token} count={left} />
                </span>
              ))}
            </div>
            {bankInPhotos && <BankCheck differences={bankDifferences(position, bankInPhotos)} />}
          </section>

          {position.players.map((player, seat) => (
            <PlayerEditor
              key={seat}
              name={names[seat]}
              player={player}
              position={position}
              catalog={catalog}
              onChange={(changed) => setPlayer(seat, changed)}
              onNoble={(id) => moveNoble(seat, id)}
            />
          ))}
        </>
      )}

      <footer>
        {error && <p role="alert">{error}</p>}
        <button className="primary" disabled={!ready || sending} onClick={submit}>
          {correcting ? text.saveCorrection : text.startTable}
        </button>
      </footer>

      {slot && (
        <CardPicker
          key={`${slot.row}-${slot.slot}`}
          title={text.chooseCard(tier, slot.slot + 1)}
          options={freeCards(position, catalog, tier)}
          catalog={catalog}
          cancelLabel={current === null ? text.done : text.clearSlot}
          onPick={(card) => placeCard(slot, card)}
          onCancel={() => (current === null ? setSlot(null) : placeCard(slot, null))}
        />
      )}

      {choosingNobles && (
        <Sheet
          title={text.chooseNobles(nobleCount(count))}
          cancelLabel={text.done}
          onCancel={() => setChoosingNobles(false)}
        >
          <div className="noble-choices">
            {catalog.nobles.map((noble, id) => {
              const taken = position.players.some((player) => player.nobles.includes(id))
              return (
                !taken && (
                  <NobleView
                    key={id}
                    noble={noble}
                    selected={position.nobles.includes(id)}
                    onSelect={() => toggleNoble(id)}
                  />
                )
              )
            })}
          </div>
        </Sheet>
      )}
    </main>
  )
}

function BankCheck({ differences }: { differences: BankDifference[] }) {
  if (differences.length === 0) return null
  return (
    <div role="status" className="hint">
      {text.scan.bankDiffers}
      <ul>
        {differences.map(({ token, seen, expected }) => (
          <li key={token}>{text.scan.bankDifference(tokenName(token), seen, expected)}</li>
        ))}
      </ul>
    </div>
  )
}
