import { SHAPES, TOKENS } from '../gems'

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
