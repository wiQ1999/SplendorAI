import { useEffect, useId, useRef } from 'react'
import type { GameState } from '../api'
import { onlyPerson, type Outcome, standingsOf } from '../finale'
import { prefersStillness } from '../motion'
import { confetti, EMISSION, playParticles, shatter } from '../particles'
import { text } from '../text'

interface Props {
  game: GameState
  outcome: Outcome
  onPlayAgain: () => void
  onClose: () => void
}

/** Celebrates a won game with confetti. A lost one breaks a gem and takes the colors away. */
export function Finale({ game, outcome, onPlayAgain, onClose }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const canvas = useRef<HTMLCanvasElement>(null)
  const emblem = useRef<HTMLDivElement>(null)
  const titleId = useId()

  useEffect(() => {
    const element = dialog.current
    element?.showModal()
    return () => element?.close()
  }, [])

  useEffect(() => {
    if (!canvas.current || prefersStillness()) return
    const center = () => {
      const box = emblem.current?.getBoundingClientRect() ?? new DOMRect()
      return { x: box.left + box.width / 2, y: box.top + box.height / 2 }
    }
    const effect = outcome === 'win' ? confetti : shatter(center)
    return playParticles(canvas.current, effect, EMISSION[outcome])
  }, [outcome])

  const standings = standingsOf(game)
  const winners = standings.filter(({ won }) => won)
  const names = winners.map(({ name }) => name).join(', ')
  const you = onlyPerson(game)
  const result = winners.length === 1 ? text.wins(names) : text.sharedWin(names)
  const title = outcome === 'loss' ? text.finale.loss : you === null ? result : text.finale.win
  const best = winners[0].points

  return (
    <dialog
      ref={dialog}
      className={`finale ${outcome}`}
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
    >
      <section className="finale-panel">
        <div ref={emblem} className="emblem" aria-hidden="true">
          {outcome === 'win' ? <WonGem /> : <BrokenGem />}
        </div>
        <h2 id={titleId}>{title}</h2>
        <p>
          {outcome === 'win'
            ? text.finale.winNote(text.points(best))
            : text.finale.lossNote(result, text.points(best))}
        </p>
        <ol className="standings">
          {standings.map(({ seat, name, points, won }) => (
            <li key={seat} className={won ? 'won' : undefined}>
              <span>{name}</span>
              <b>{text.points(points)}</b>
            </li>
          ))}
        </ol>
        <div className="buttons">
          <button className="primary" onClick={onPlayAgain}>
            {text.playAgain}
          </button>
          <button className="quiet" onClick={onClose}>
            {text.finale.showTable}
          </button>
        </div>
      </section>
      <canvas ref={canvas} aria-hidden="true" />
    </dialog>
  )
}

/** Facets of a cut gem seen from the side, with the light that each one reflects. */
const FACETS: [string, number][] = [
  ['25,5 75,5 65,32 35,32', 0.55],
  ['25,5 35,32 3,32', 0.3],
  ['75,5 97,32 65,32', 0.1],
  ['3,32 35,32 50,88', 0.12],
  ['35,32 65,32 50,88', 0.32],
  ['65,32 97,32 50,88', -0.22],
]

function CutGem() {
  return (
    <>
      <polygon className="gem-body" points="25,5 75,5 97,32 50,88 3,32" />
      {FACETS.map(([points, light]) => (
        <polygon
          key={points}
          points={points}
          fill={light > 0 ? '#ffffff' : '#000000'}
          fillOpacity={Math.abs(light)}
        />
      ))}
      <path className="gem-edges" d="M25 5H75L97 32 50 88 3 32ZM3 32H97M25 5 35 32 50 88 65 32 75 5" />
    </>
  )
}

function WonGem() {
  return (
    <>
      <span className="rays" />
      <svg className="gem" viewBox="0 0 100 92">
        <CutGem />
      </svg>
    </>
  )
}

/** The line along which the gem breaks. */
const CRACK = '54,5 45,21 58,36 46,54 55,68 50,88'

function BrokenGem() {
  const id = useId()
  return (
    <svg className="gem" viewBox="0 0 100 92">
      <clipPath id={`${id}-left`}>
        <polygon points={`-5,0 54,0 ${CRACK} 50,95 -5,95`} />
      </clipPath>
      <clipPath id={`${id}-right`}>
        <polygon points={`105,0 54,0 ${CRACK} 50,95 105,95`} />
      </clipPath>
      {(['left', 'right'] as const).map((side) => (
        <g key={side} className={`half ${side}`}>
          <g clipPath={`url(#${id}-${side})`}>
            <CutGem />
          </g>
        </g>
      ))}
      <polyline className="crack" points={CRACK} pathLength={1} />
      <path className="crack" d="M45 21 30 27 20 24M58 36 74 42 80 38M46 54 36 57" pathLength={1} />
    </svg>
  )
}
