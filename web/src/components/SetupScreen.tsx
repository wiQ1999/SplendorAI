import { type FormEvent, useState } from 'react'
import type { BotKind, Seat, SeatKind } from '../api'
import { text } from '../text'

const COUNTS = [2, 3, 4]

/** The first opponents offered: strong, quick enough, and each of a different kind. */
const FAVORITES: BotKind[] = ['alphazero', 'ppo', 'trees', 'mcts', 'evolved', 'greedy']

function defaultSeats(bots: BotKind[]): Seat[] {
  const opponents = FAVORITES.filter((kind) => bots.includes(kind)).slice(0, 3)
  return [
    { name: text.you, kind: 'human' },
    ...opponents.map((kind) => ({ name: text.kindNames[kind], kind })),
  ]
}

interface Props {
  bots: BotKind[]
  error: string | null
  onStart: (seats: Seat[]) => Promise<void>
  onTable: () => void
  onRules: () => void
  onStrategy: () => void
}

export function SetupScreen({ bots, error, onStart, onTable, onRules, onStrategy }: Props) {
  const [count, setCount] = useState(2)
  const [seats, setSeats] = useState(() => defaultSeats(bots))
  const [starting, setStarting] = useState(false)

  const update = (index: number, change: Partial<Seat>) =>
    setSeats(seats.map((seat, i) => (i === index ? { ...seat, ...change } : seat)))

  const freeName = (index: number, base: string) => {
    const taken = seats.filter((_, i) => i !== index).map((seat) => seat.name)
    const numbered = seats.map((_, i) => `${base} ${i + 2}`)
    return [base, ...numbered].find((name) => !taken.includes(name)) ?? base
  }

  const changeKind = (index: number, kind: SeatKind) => {
    const baseName = seats[index].name.replace(/ \d+$/, '')
    const isDefaultName = Object.values(text.kindNames).includes(baseName)
    update(index, isDefaultName ? { kind, name: freeName(index, text.kindNames[kind]) } : { kind })
  }

  const playing = seats.slice(0, count)
  const ready = playing.every((seat) => seat.name.trim())

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setStarting(true)
    await onStart(playing)
    setStarting(false)
  }

  return (
    <main className="setup">
      <h1>{text.title}</h1>
      <form onSubmit={submit}>
        <fieldset>
          <legend>{text.players}</legend>
          <div className="counts">
            {COUNTS.map((value) => (
              <label key={value}>
                <input
                  type="radio"
                  name="count"
                  checked={count === value}
                  onChange={() => setCount(value)}
                />
                {value}
              </label>
            ))}
          </div>
        </fieldset>

        <ol className="seats">
          {playing.map((seat, index) => (
            <li key={index}>
              <input
                aria-label={text.seatName(index + 1)}
                value={seat.name}
                maxLength={20}
                required
                onChange={(event) => update(index, { name: event.target.value })}
              />
              <select
                aria-label={text.seatKind(index + 1)}
                value={seat.kind}
                onChange={(event) => changeKind(index, event.target.value as SeatKind)}
              >
                {(['human', ...bots] as const).map((kind) => (
                  <option key={kind} value={kind}>
                    {text.kinds[kind]}
                  </option>
                ))}
              </select>
            </li>
          ))}
        </ol>
        <p className="hint">{text.seatOrder}</p>

        {error && <p role="alert">{error}</p>}
        <button className="primary" disabled={!ready || starting}>
          {text.start}
        </button>
      </form>
      <section className="other-modes">
        <button className="quiet" onClick={onTable}>
          {text.followTable}
        </button>
        <p className="hint">{text.followTableHint}</p>
        <button className="quiet" onClick={onRules}>
          {text.howToPlay}
        </button>
        <button className="quiet" onClick={onStrategy}>
          {text.strategy.title}
        </button>
      </section>
    </main>
  )
}
