import { useState } from 'react'
import type { Review } from '../api'
import { isFlagged } from '../format'

const PREVIEW = 8

interface Props {
  reviews: Review[]
  selected: number | null
}

export function ReviewList({ reviews, selected }: Props) {
  const [filter, setFilter] = useState<'all' | 'flagged'>('all')
  const [expanded, setExpanded] = useState(false)
  const flagged = reviews.filter((r) => isFlagged(r.classification)).length
  const shown = reviews
    .map((r, i) => ({ r, i }))
    .filter(({ r, i }) => filter === 'all' || isFlagged(r.classification) || i === selected)
  // Keep the page short, but always include a review picked from the chart.
  const visible = expanded ? shown : shown.filter(({ i }, pos) => pos < PREVIEW || i === selected)

  return (
    <section className="review-list" aria-labelledby="reviews-title">
      <div className="section-head">
        <h3 id="reviews-title">The reviews</h3>
        <div className="segmented" role="tablist" aria-label="Filter reviews">
          <button role="tab" aria-selected={filter === 'all'} onClick={() => setFilter('all')}>
            All {reviews.length}
          </button>
          <button role="tab" aria-selected={filter === 'flagged'} onClick={() => setFilter('flagged')}>
            Flagged {flagged}
          </button>
        </div>
      </div>
      <ol data-testid="review-list">
        {visible.map(({ r, i }) => (
          <li
            key={i}
            id={`review-${i}`}
            className={`${isFlagged(r.classification) ? 'is-flagged' : ''}${selected === i ? ' is-selected' : ''}`}
          >
            <blockquote>{r.review_text}</blockquote>
            <p className="review-meta">
              <span className="reviewer">{r.reviewer_name || 'Anonymous'}</span>
              <span className={`tag ${isFlagged(r.classification) ? 'series-flagged' : 'series-original'}`}>
                {isFlagged(r.classification) ? 'Machine-written' : r.classification === 'Original' ? 'Looks genuine' : 'Not classified'}
              </span>
              {typeof r.relevance_score === 'number' && <span>{r.relevance_score.toFixed(0)}% relevant</span>}
            </p>
          </li>
        ))}
        {shown.length === 0 && <li className="empty">No reviews were flagged.</li>}
      </ol>
      {shown.length > visible.length && (
        <button className="secondary show-all" onClick={() => setExpanded(true)}>
          Show all {shown.length} reviews
        </button>
      )}
    </section>
  )
}
