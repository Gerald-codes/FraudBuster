import type { Tone } from '../format'

const LABEL: Record<Tone, string> = { good: 'Good', warn: 'Warning', serious: 'Concern', critical: 'Critical' }

/** Status shape + accessible label, so status never relies on colour alone. */
export function StatusIcon({ tone }: { tone: Tone }) {
  return (
    <svg className={`status-icon tone-${tone}`} viewBox="0 0 16 16" width="16" height="16" role="img" aria-label={LABEL[tone]}>
      {tone === 'good' && (
        <>
          <circle cx="8" cy="8" r="7" />
          <path d="M4.8 8.3l2.1 2.1 4.3-4.6" className="glyph" />
        </>
      )}
      {(tone === 'warn' || tone === 'serious') && (
        <>
          <path d="M8 1.5l7 12.5H1z" />
          <path d="M8 6v3.6M8 11.6v.1" className="glyph" />
        </>
      )}
      {tone === 'critical' && (
        <>
          <rect x="1.5" y="1.5" width="13" height="13" rx="3" />
          <path d="M5.5 5.5l5 5M10.5 5.5l-5 5" className="glyph" />
        </>
      )}
    </svg>
  )
}
