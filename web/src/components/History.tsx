import { useRef, useState } from 'react'
import type { Catalog, GameState } from '../api'
import { describeMove, text } from '../text'

interface Props {
  game: GameState
  catalog: Catalog
}

/** The last move, always visible, and the full list of moves below the board on demand. */
export function History({ game, catalog }: Props) {
  const [open, setOpen] = useState(false)
  const list = useRef<HTMLOListElement>(null)
  const last = game.log.at(-1)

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
          {last
            ? `${game.players[last.seat].name} ${describeMove(last, catalog)}`
            : text.noMoves}
        </span>
        <span aria-hidden="true">{open ? '▴' : '▾'}</span>
      </button>
      {open && (
        <ol className="history" ref={list}>
          {game.log
            .map((entry, index) => (
              <li key={index}>
                <span className="round">{entry.round + 1}</span>
                <b>{game.players[entry.seat].name}</b>
                <span>{describeMove(entry, catalog)}</span>
              </li>
            ))
            .reverse()}
        </ol>
      )}
    </>
  )
}
