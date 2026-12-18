import { TOKENS } from '../gems'

/** Every color has its own shape, so colors are never the only cue. */
const SHAPES = [
  'M12 3 21 12 12 21 3 12Z',
  'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Z',
  'M8 3h8l4 4v10l-4 4H8l-4-4V7Z',
  'M12 3l8 4.8v8.4L12 21l-8-4.8V7.8Z',
  'M5 5h14v14H5Z',
  'M12 2.5l2.8 6 6.5.8-4.8 4.5 1.3 6.5L12 17l-5.8 3.3 1.3-6.5L2.7 9.3l6.5-.8Z',
]

export function GemIcon({ token }: { token: number }) {
  return (
    <svg className={`icon ${TOKENS[token]}`} viewBox="0 0 24 24" aria-hidden="true">
      <path d={SHAPES[token]} />
    </svg>
  )
}

/** Tokens are always round chips; cards are always upright rectangles. */
export function Chip({ token, count }: { token: number; count?: number }) {
  return (
    <span className={count === 0 ? `chip none ${TOKENS[token]}` : `chip ${TOKENS[token]}`}>
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <circle className="rim" cx="12" cy="12" r="11" />
        <path className="face" d={SHAPES[token]} transform="translate(3.6 3.6) scale(.7)" />
      </svg>
      {count !== undefined && <b>{count}</b>}
    </span>
  )
}

/** Number of owned cards of one color, drawn as a small stack of cards. */
export function CardStack({ gem, count }: { gem: number; count: number }) {
  const classes = ['stack', TOKENS[gem], count === 0 && 'none', count > 1 && 'many']
  return <b className={classes.filter(Boolean).join(' ')}>{count}</b>
}

export function Costs({ counts }: { counts: number[] }) {
  return (
    <span className="costs">
      {counts.map((count, gem) => count > 0 && <Chip key={gem} token={gem} count={count} />)}
    </span>
  )
}
