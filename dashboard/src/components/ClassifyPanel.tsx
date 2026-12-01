import { useState, type FormEvent } from 'react'
import { api, ApiError, type ClassifyResponse } from '../api'
import { isFlagged } from '../format'
import { SkeletonBlock } from './Skeleton'

export function ClassifyPanel() {
  const [text, setText] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<ClassifyResponse | null>(null)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setLoading(true)
    setError(null)
    try {
      setResult(await api.classify(text))
    } catch (err) {
      setResult(null)
      setError(err instanceof ApiError ? err.message : 'Something went wrong.')
    } finally {
      setLoading(false)
    }
  }

  const flagged = isFlagged(result?.classification)

  return (
    <section className="tool" aria-labelledby="classify-title">
      <h2 id="classify-title">Test one review</h2>
      <p className="tool-note">Paste any review to see what the classifier thinks of it.</p>
      <form onSubmit={submit}>
        <textarea
          rows={4}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="This product is amazing, highly recommend to everyone…"
          aria-label="Review text"
          maxLength={5000}
        />
        <button type="submit" className="secondary" disabled={loading || !text.trim()}>
          {loading ? 'Classifying…' : 'Classify review'}
        </button>
      </form>
      {error && <p className="error" role="alert">{error}</p>}
      {loading && (
        <div className="classify-result" aria-hidden="true">
          <SkeletonBlock width={14} height={14} radius={3} />
          <SkeletonBlock width={170} height={16} />
        </div>
      )}
      {!loading && result && (
        <div className={`classify-result ${flagged ? 'series-flagged' : 'series-original'}`} data-testid="classify-result">
          <span className="swatch" />
          <p>
            <strong>{flagged ? 'Machine-written' : 'Looks genuine'}</strong>
            <span>{(result.confidence * 100).toFixed(1)}% confidence</span>
          </p>
        </div>
      )}
    </section>
  )
}
