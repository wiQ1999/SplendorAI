import { GEMS } from '../gems'
import type { Picks } from '../moves'
import { text, tokenName } from '../text'
import { Chip } from './Token'

interface Props {
  counts: number[]
  picks: Picks
  active: boolean
  onPick: (gem: number) => void
}

export function Bank({ counts, picks, active, onPick }: Props) {
  return (
    <div className="bank" aria-label={text.bank} role="group">
      {counts.map((count, token) => (
        <button
          key={token}
          className="pile"
          data-spot={`bank-${token}`}
          aria-label={text.pile(tokenName(token), count)}
          aria-pressed={picks[token] > 0}
          disabled={!active || token >= GEMS.length || count === 0}
          onClick={() => onPick(token)}
        >
          <Chip token={token} />
          <b>{count}</b>
          {picks[token] > 0 && <span className="picked">+{picks[token]}</span>}
        </button>
      ))}
    </div>
  )
}
