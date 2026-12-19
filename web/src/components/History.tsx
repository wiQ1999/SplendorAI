import { useRef, useState } from 'react'
import type { Catalog, GameState, LogEntry } from '../api'
import { CORRECTION } from '../moves'
import { describeAction, describeCounts, text } from '../text'
import { Costs } from './Token'

interface Props {
  game: GameState
  catalog: Catalog
}

/** The last move, always visible, and the full list of moves below the board on demand. */
export function History({ game, catalog }: Props) {
  const [open, setOpen] = useState(false)
  const list = useRef<HTMLOListElement>(null)
  const last = game.log.at(-1)

  const nameOf = (entry: LogEntry) =>
    entry.move === CORRECTION ? '' : game.players[entry.seat].name

  const toggle = () => {
    setOpen(!open)
    if (!open) {
      requestAnimationFrame(() =>
        list.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }),
      )
    }
  }

  return (
    <>
      <button className="history-bar" aria-expanded={open} onClick={toggle}>
        <b>{text.history}</b>
        <span className="last-move">
          {last ? (
            <>
              {nameOf(last)} <Move entry={last} catalog={catalog} />
            </>
          ) : (
            text.noMoves
          )}
        </span>
        <span aria-hidden="true">{open ? '▴' : '▾'}</span>
      </button>
      {open && (
        <ol className="history" ref={list}>
          {game.log
            .map((entry, index) => (
              <li key={index}>
                <span className="round">{entry.round + 1}</span>
                <b>{nameOf(entry)}</b>
                <span className="move">
                  <Move entry={entry} catalog={catalog} />
                </span>
              </li>
            ))
            .reverse()}
        </ol>
      )}
    </>
  )
}

/** What a player did; a bought or reserved card comes with its price. */
function Move({ entry, catalog }: { entry: LogEntry; catalog: Catalog }) {
  const cost = entry.card === null ? null : catalog.cards[entry.card].cost
  return (
    <>
      {describeAction(entry, catalog)}
      {cost && (
        <span className="price" role="img" aria-label={text.log.price(describeCounts(cost))}>
          <Costs counts={cost} />
        </span>
      )}
      {entry.noble !== null && text.log.separator + text.log.noble}
    </>
  )
}
