export function formatDuration(ms: number) {
  return ms < 1000 ? `${Math.round(ms)} ms` : `${(ms / 1000).toFixed(1)} s`
}

export function pct(v: number | null | undefined, digits = 0) {
  return typeof v === 'number' ? `${v.toFixed(digits)}%` : '–'
}

export type Tone = 'good' | 'warn' | 'serious' | 'critical'

/** The gateway's verdicts, from best to worst (flask-app/review_recommendation.py). */
export const VERDICTS: Record<string, { tone: Tone; advice: string }> = {
  BUY: { tone: 'good', advice: 'Reviews look genuine and talk about the product.' },
  CONSIDER: { tone: 'warn', advice: 'Mixed signals. Read the flagged reviews before you decide.' },
  CAUTION: { tone: 'serious', advice: 'A lot of these reviews look machine-written.' },
  AVOID: { tone: 'critical', advice: "Most reviews look fake. We wouldn't trust the rating." },
}

/** Insight strings arrive prefixed with an emoji; turn that into a status. */
export function parseInsight(raw: string): { tone: Tone; text: string } {
  const text = raw.replace(/^[^\p{L}\p{N}]+/u, '').trim()
  if (raw.startsWith('🚨')) return { tone: 'critical', text }
  if (raw.startsWith('⚠')) return { tone: 'warn', text }
  return { tone: 'good', text }
}

export function isFlagged(classification?: string) {
  return classification === 'Machine-generated'
}
