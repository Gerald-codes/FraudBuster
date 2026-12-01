import type { ProductSummary } from '../api'
import { pct, VERDICTS } from '../format'
import { RecentProductsSkeleton } from './Skeleton'
import { StatusIcon } from './StatusIcon'

interface Props {
  products: ProductSummary[]
  loading: boolean
  error: string | null
  onOpen: (url: string) => void
  onRefresh: () => void
}

export function RecentProducts({ products, loading, error, onOpen, onRefresh }: Props) {
  return (
    <section className="tool" aria-labelledby="recent-title">
      <div className="section-head">
        <h2 id="recent-title">Recently checked</h2>
        <button className="link" onClick={onRefresh} disabled={loading}>
          {loading ? 'Refreshing…' : 'Refresh'}
        </button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {!error && products.length === 0 && !loading && (
        <p className="tool-note">Nothing checked yet. Paste a product link above to start.</p>
      )}
      {!error && products.length === 0 && loading && <RecentProductsSkeleton />}
      {products.length > 0 && (
        <table className={`recent${loading ? ' is-refreshing' : ''}`} data-testid="recent-products">
          <thead>
            <tr>
              <th scope="col">Product</th>
              <th scope="col" className="num">Genuine</th>
              <th scope="col">Verdict</th>
            </tr>
          </thead>
          <tbody>
            {products.map((p) => {
              const v = p.recommendation ? VERDICTS[p.recommendation.toUpperCase()] : undefined
              return (
                <tr key={p.url}>
                  <td>
                    <button
                      className="row-link"
                      onClick={() => onOpen(p.url)}
                      title={p.product_name ?? p.url ?? undefined}
                    >
                      {p.product_name ?? p.url}
                    </button>
                  </td>
                  <td className="num">{pct(p.authentic_reviews_score)}</td>
                  <td className="verdict-cell">
                    {v && <StatusIcon tone={v.tone} />}
                    {p.recommendation ?? '–'}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      )}
    </section>
  )
}
