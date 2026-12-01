import { useState, type FormEvent } from 'react'

interface Props {
  loading: boolean
  onSubmit: (url: string) => void
}

export function ScanForm({ loading, onSubmit }: Props) {
  const [url, setUrl] = useState('')

  function submit(e: FormEvent) {
    e.preventDefault()
    if (url.trim()) onSubmit(url.trim())
  }

  return (
    <form className="scan" onSubmit={submit}>
      <label htmlFor="product-url" className="scan-label">
        Paste an Amazon.sg product link
      </label>
      <div className="scan-row">
        <input
          id="product-url"
          type="url"
          inputMode="url"
          placeholder="https://www.amazon.sg/…/dp/B0BS1QCFHX"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          aria-label="Amazon product URL"
          required
        />
        <button type="submit" className="primary" disabled={loading}>
          {loading ? 'Checking reviews…' : 'Check reviews'}
        </button>
      </div>
      <p className="scan-note">
        {loading
          ? 'Not seen before? We scrape it live and classify every review — can take up to a minute.'
          : 'We flag reviews that look machine-written and score how much they actually say about the product.'}
      </p>
    </form>
  )
}
