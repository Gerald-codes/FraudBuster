import type { ScoreBreakdown as Breakdown } from '../api'

const ROWS: { key: keyof Breakdown['max_points']; label: string; hint: string }[] = [
  { key: 'authenticity', label: 'Genuine reviews', hint: 'Share of reviews the classifier thinks a person wrote' },
  { key: 'relevance', label: 'Talks about the product', hint: 'How closely reviews match the listed features' },
  { key: 'rating', label: 'Amazon rating', hint: 'The star rating, scaled' },
  { key: 'volume', label: 'Review volume', hint: 'More reviews on Amazon, more confidence' },
]

export function ScoreBreakdown({ breakdown, total }: { breakdown: Breakdown; total?: number }) {
  return (
    <section className="breakdown" aria-labelledby="breakdown-title">
      <h3 id="breakdown-title">How the score adds up</h3>
      <table className="points" data-testid="score-breakdown">
        <tbody>
          {ROWS.map(({ key, label, hint }) => {
            const earned = breakdown[key] ?? 0
            const max = breakdown.max_points?.[key] || 1
            const share = Math.max(0, Math.min(1, earned / max))
            return (
              <tr key={key} title={hint}>
                <th scope="row">{label}</th>
                <td className="points-bar">
                  <span className="track">
                    <span className="fill" style={{ width: `${share * 100}%` }} />
                  </span>
                </td>
                <td className="points-num">
                  {earned.toFixed(1)}
                  <span> / {max}</span>
                </td>
              </tr>
            )
          })}
        </tbody>
        {typeof total === 'number' && (
          <tfoot>
            <tr>
              <th scope="row">Overall</th>
              <td />
              <td className="points-num">{total.toFixed(1)}<span> / 100</span></td>
            </tr>
          </tfoot>
        )}
      </table>
      {typeof breakdown.confidence_multiplier === 'number' && breakdown.confidence_multiplier < 1 && (
        <p className="footnote">
          Scaled to {Math.round(breakdown.confidence_multiplier * 100)}% because only a few reviews could be analysed.
        </p>
      )}
    </section>
  )
}
