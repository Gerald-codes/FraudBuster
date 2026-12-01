interface BlockProps {
  width?: string | number
  height?: string | number
  radius?: string | number
  className?: string
}

export function SkeletonBlock({ width = '100%', height = '1em', radius = 4, className = '' }: BlockProps) {
  return (
    <span
      className={`skeleton-block ${className}`}
      style={{ width, height, borderRadius: radius }}
      aria-hidden="true"
    />
  )
}

/** Mirrors the shape of the real .report card so nothing jumps when results arrive. */
export function ReportSkeleton() {
  return (
    <article className="report skeleton-report" aria-busy="true" aria-live="polite">
      <span className="sr-only">Analysing product reviews…</span>
      <div className="verdict">
        <div className="verdict-main">
          <SkeletonBlock width="70%" height={30} />
          <div style={{ marginTop: 10 }}>
            <SkeletonBlock width="45%" height={16} />
          </div>
          <div style={{ marginTop: 18 }}>
            <SkeletonBlock width="85%" height={19} />
          </div>
          <div style={{ marginTop: 10 }}>
            <SkeletonBlock width="55%" height={16} />
          </div>
        </div>
        <div className="stamp skeleton-stamp">
          <SkeletonBlock width={100} height={34} />
          <div style={{ marginTop: 10 }}>
            <SkeletonBlock width={70} height={26} />
          </div>
        </div>
      </div>

      <div className="strip skeleton-strip">
        <div style={{ marginBottom: 14 }}>
          <SkeletonBlock width={140} height={18} />
        </div>
        <div className="skeleton-bars">
          {Array.from({ length: 28 }).map((_, i) => (
            <SkeletonBlock
              key={i}
              className="skeleton-bar"
              height={`${30 + ((i * 37) % 60)}%`}
              radius={2}
            />
          ))}
        </div>
      </div>

      <div className="report-grid">
        <section>
          <SkeletonBlock width={160} height={18} />
          <div style={{ marginTop: 16, display: 'grid', gap: 10 }}>
            {Array.from({ length: 4 }).map((_, i) => (
              <SkeletonBlock key={i} height={14} />
            ))}
          </div>
        </section>
        <section>
          <SkeletonBlock width={100} height={18} />
          <div style={{ marginTop: 16, display: 'grid', gap: 12 }}>
            {Array.from({ length: 3 }).map((_, i) => (
              <SkeletonBlock key={i} height={14} width={`${90 - i * 12}%`} />
            ))}
          </div>
        </section>
      </div>
    </article>
  )
}

export function RecentProductsSkeleton({ rows = 4 }: { rows?: number }) {
  return (
    <table className="recent skeleton-recent" aria-hidden="true">
      <tbody>
        {Array.from({ length: rows }).map((_, i) => (
          <tr key={i}>
            <td><SkeletonBlock width={`${70 - i * 6}%`} height={15} /></td>
            <td className="num"><SkeletonBlock width={30} height={15} /></td>
            <td><SkeletonBlock width={90} height={15} /></td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
