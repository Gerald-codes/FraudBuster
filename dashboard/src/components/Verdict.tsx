import type { AnalyzeResponse } from '../api'
import { formatDuration, VERDICTS } from '../format'

const SOURCE: Record<string, string> = {
  cache: 'Answered from cache',
  database: 'Loaded from database',
  fresh: 'Freshly scraped and classified',
}

interface Props {
  data: AnalyzeResponse
  elapsedMs: number | null
  flagged: number
}

export function Verdict({ data, elapsedMs, flagged }: Props) {
  const { result, source } = data
  const rec = result.recommendation ?? {}
  const word = (rec.recommendation ?? rec.action ?? '').toUpperCase()
  const verdict = VERDICTS[word]
  const analysed = result.reviews.length

  return (
    <div className="verdict">
      <div className="verdict-main">
        <h2 className="product-name">{result.product_name}</h2>
        <p className="product-meta">
          {result.average_rating ? <>Rated {result.average_rating.toFixed(1)} out of 5 on Amazon</> : 'No Amazon rating'}
          {result.total_reviews ? <>, {result.total_reviews.toLocaleString()} reviews in total</> : null}
        </p>
        {verdict && <p className="verdict-advice">{verdict.advice}</p>}
        <p className="verdict-counts">
          <strong>{flagged}</strong> of <strong>{analysed}</strong> reviews flagged as machine-written
        </p>
      </div>

      <div className={`stamp tone-${verdict?.tone ?? 'warn'}`} data-testid="verdict-stamp">
        <span className="stamp-word">{word || '–'}</span>
        {typeof rec.overall_score === 'number' && (
          <span className="stamp-score">
            {rec.overall_score.toFixed(0)}
            <span className="stamp-out">/100</span>
          </span>
        )}
        {rec.risk_level?.level && <span className="stamp-risk">{rec.risk_level.level.toLowerCase()} risk</span>}
      </div>

      <p className="source-line" data-testid="result-source">
        {SOURCE[source] ?? source}
        {elapsedMs !== null && <> in {formatDuration(elapsedMs)}</>}
      </p>
    </div>
  )
}
