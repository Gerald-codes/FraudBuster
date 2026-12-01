import { parseInsight } from '../format'
import { StatusIcon } from './StatusIcon'

export function Insights({ insights }: { insights: string[] }) {
  if (insights.length === 0) return null
  return (
    <section className="insights" aria-labelledby="insights-title">
      <h3 id="insights-title">What stood out</h3>
      <ul>
        {insights.map((raw, i) => {
          const { tone, text } = parseInsight(raw)
          return (
            <li key={i}>
              <StatusIcon tone={tone} />
              <span>{text}</span>
            </li>
          )
        })}
      </ul>
    </section>
  )
}
