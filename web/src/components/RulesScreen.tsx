import { text } from '../text'

export function RulesScreen({ onBack }: { onBack: () => void }) {
  return (
    <main className="rules">
      <h1>{text.rules.title}</h1>
      <p>{text.rules.goal}</p>
      {text.rules.sections.map(({ title, points }) => (
        <section key={title}>
          <h2>{title}</h2>
          <ul>
            {points.map((point) => (
              <li key={point}>{point}</li>
            ))}
          </ul>
        </section>
      ))}
      <button className="primary" onClick={onBack}>
        {text.back}
      </button>
    </main>
  )
}
