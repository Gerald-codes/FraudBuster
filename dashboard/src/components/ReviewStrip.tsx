import { useEffect, useRef, useState } from 'react'
import type { Review } from '../api'
import { isFlagged } from '../format'

interface Props {
  reviews: Review[]
  onSelect: (index: number) => void
}

const HEIGHT = 150
const PAD = { top: 8, right: 4, bottom: 8, left: 36 }
const GAP = 2
const MAX_BAR = 56

function barPath(x: number, y: number, w: number, h: number) {
  // Flat-topped, like the bars on a barcode.
  return `M${x},${y + h}V${y}H${x + w}V${y + h}Z`
}

/**
 * One bar per review: colour = classification, height = relevance to the
 * product's listed features. Reads like a barcode for the product's reviews.
 */
export function ReviewStrip({ reviews, onSelect }: Props) {
  const wrapRef = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(640)
  const [hover, setHover] = useState<number | null>(null)

  useEffect(() => {
    const el = wrapRef.current
    if (!el) return
    const ro = new ResizeObserver(([entry]) => setWidth(Math.max(240, entry.contentRect.width)))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  const n = reviews.length
  const plotW = width - PAD.left - PAD.right
  const plotH = HEIGHT - PAD.top - PAD.bottom
  const barW = Math.min(MAX_BAR, Math.max(2, (plotW - GAP * (n - 1)) / Math.max(n, 1)))
  const step = barW + GAP
  const y = (v: number) => PAD.top + plotH - (Math.max(0, Math.min(100, v)) / 100) * plotH

  const flaggedCount = reviews.filter((r) => isFlagged(r.classification)).length
  const hovered = hover !== null ? reviews[hover] : null
  const tipLeft = hover !== null ? Math.min(Math.max(PAD.left + hover * step + barW / 2, 120), width - 120) : 0
  // Sit the tooltip just above the hovered bar, so short bars don't push it over the caption.
  const tipTop = hovered ? Math.min(y(hovered.relevance_score ?? 0), PAD.top + plotH - 3) - 8 : 0

  return (
    <figure className="strip" aria-labelledby="strip-title">
      <figcaption>
        <h3 id="strip-title">Every review, at a glance</h3>
        <p>One bar per review — taller means more relevant. Click a bar to jump to it.</p>
        <ul className="legend">
          <li><span className="swatch series-original" />Looks genuine <strong>{n - flaggedCount}</strong></li>
          <li><span className="swatch series-flagged" />Machine-written <strong>{flaggedCount}</strong></li>
        </ul>
      </figcaption>

      <div className="strip-plot" ref={wrapRef}>
        <svg
          width={width}
          height={HEIGHT}
          role="img"
          aria-label={`${n} reviews: ${n - flaggedCount} look genuine, ${flaggedCount} look machine-written.`}
          data-testid="review-strip"
        >
          {[0, 50, 100].map((t) => (
            <g key={t} className="grid">
              <line x1={PAD.left} x2={width - PAD.right} y1={y(t)} y2={y(t)} />
              <text x={PAD.left - 8} y={y(t)} dy="0.32em" textAnchor="end">{t}%</text>
            </g>
          ))}
          {reviews.map((r, i) => {
            const rel = typeof r.relevance_score === 'number' ? r.relevance_score : 0
            const top = Math.min(y(rel), PAD.top + plotH - 3)
            const x = PAD.left + i * step
            return (
              <g key={i}>
                <path
                  d={barPath(x, top, barW, PAD.top + plotH - top)}
                  className={`bar ${isFlagged(r.classification) ? 'series-flagged' : 'series-original'}${hover === i ? ' is-hover' : ''}${hover !== null && hover !== i ? ' is-dim' : ''}`}
                />
                {/* Hit target: the whole column, wider than the mark */}
                <rect
                  x={x - GAP / 2}
                  y={PAD.top}
                  width={step}
                  height={plotH}
                  className="hit"
                  onMouseEnter={() => setHover(i)}
                  onMouseLeave={() => setHover(null)}
                  onClick={() => onSelect(i)}
                />
              </g>
            )
          })}
        </svg>

        {hovered && (
          <div className="tooltip" style={{ left: tipLeft, top: tipTop }} role="status">
            <div className="tooltip-head">
              <span className={`swatch ${isFlagged(hovered.classification) ? 'series-flagged' : 'series-original'}`} />
              {hovered.reviewer_name || 'Anonymous'}
            </div>
            <div className="tooltip-row">
              {isFlagged(hovered.classification) ? 'Machine-written' : 'Looks genuine'}
              <span>{typeof hovered.relevance_score === 'number' ? `${hovered.relevance_score.toFixed(0)}% relevant` : ''}</span>
            </div>
            <p>{hovered.review_text.length > 110 ? `${hovered.review_text.slice(0, 110)}…` : hovered.review_text}</p>
          </div>
        )}
      </div>
    </figure>
  )
}
