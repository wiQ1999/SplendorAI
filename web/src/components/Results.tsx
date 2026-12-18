import type { GameState } from '../api'
import { text } from '../text'

interface Props {
  game: GameState
  onPlayAgain: () => void
  onLeave: () => void
}

export function Results({ game, onPlayAgain, onLeave }: Props) {
  const winners = game.players.filter((_, seat) => (game.rewards?.[seat] ?? 0) > 0)
  const names = winners.map((player) => player.name).join(', ')
  const headline = winners.length === 1 ? text.wins(names) : text.sharedWin(names)
  const standings = [...game.players].sort(
    (a, b) => b.points - a.points || a.cards.length - b.cards.length,
  )

  return (
    <section className="results" aria-live="polite">
      <h2>{game.phase === 'stalemate' ? text.stalemate : headline}</h2>
      <ol>
        {standings.map((player, index) => (
          <li key={index}>
            <b>{player.name}</b> {text.result(text.points(player.points), player.cards.length)}
          </li>
        ))}
      </ol>
      <div className="buttons">
        <button className="primary" onClick={onPlayAgain}>
          {text.playAgain}
        </button>
        <button className="quiet" onClick={onLeave}>
          {text.newGame}
        </button>
      </div>
    </section>
  )
}
