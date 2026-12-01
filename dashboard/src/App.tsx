import { useCallback, useEffect, useState } from 'react'
import { api, ApiError, type AnalyzeResponse, type ProductSummary } from './api'
import { ClassifyPanel } from './components/ClassifyPanel'
import { Insights } from './components/Insights'
import { RecentProducts } from './components/RecentProducts'
import { ReviewList } from './components/ReviewList'
import { ReviewStrip } from './components/ReviewStrip'
import { ScanForm } from './components/ScanForm'
import { ScoreBreakdown } from './components/ScoreBreakdown'
import { ReportSkeleton } from './components/Skeleton'
import { SplashScreen } from './components/SplashScreen'
import { Verdict } from './components/Verdict'
import { isFlagged } from './format'

export default function App() {
  const [showSplash, setShowSplash] = useState(true)
  const [appReady, setAppReady] = useState(false)

  const [analysis, setAnalysis] = useState<AnalyzeResponse | null>(null)
  const [analyzing, setAnalyzing] = useState(false)
  const [analyzeError, setAnalyzeError] = useState<string | null>(null)
  const [elapsedMs, setElapsedMs] = useState<number | null>(null)
  const [selected, setSelected] = useState<number | null>(null)

  const [products, setProducts] = useState<ProductSummary[]>([])
  const [productsLoading, setProductsLoading] = useState(true)
  const [productsError, setProductsError] = useState<string | null>(null)

  // Only sets state after the request settles, so it's safe to call from an effect.
  const fetchProducts = useCallback(async (isInitial = false) => {
    try {
      const res = await api.products()
      setProducts(res.products)
      setProductsError(null)
    } catch (err) {
      setProductsError(err instanceof ApiError ? err.message : 'Could not load recent products.')
    } finally {
      setProductsLoading(false)
      if (isInitial) setAppReady(true)
    }
  }, [])

  const refreshProducts = useCallback(() => {
    setProductsLoading(true)
    void fetchProducts()
  }, [fetchProducts])

  useEffect(() => {
    // fetchProducts only sets state after its await, so this is not a synchronous update.
    // oxlint-disable-next-line react/set-state-in-effect
    void fetchProducts(true)
  }, [fetchProducts])

  async function analyze(url: string) {
    setAnalyzing(true)
    setAnalyzeError(null)
    setSelected(null)
    const started = performance.now()
    try {
      const res = await api.analyze(url)
      setAnalysis(res)
      setElapsedMs(performance.now() - started)
      void fetchProducts()
    } catch (err) {
      setAnalysis(null)
      setAnalyzeError(err instanceof ApiError ? err.message : 'Something went wrong.')
    } finally {
      setAnalyzing(false)
    }
  }

  // Scroll after render, so a review outside the collapsed list exists by then.
  useEffect(() => {
    if (selected === null) return
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    document.getElementById(`review-${selected}`)?.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'center' })
  }, [selected])

  const result = analysis?.result
  const flagged = result ? result.reviews.filter((r) => isFlagged(r.classification)).length : 0

  return (
    <div className="page">
      {showSplash && <SplashScreen ready={appReady} onFinished={() => setShowSplash(false)} />}
      <header className="masthead">
        <span className="wordmark">FraudBuster</span>
        <span className="masthead-note">Review checker for Amazon.sg</span>
      </header>
      <div className="barcode-strip"><span className="barcode" aria-hidden="true" /></div>

      <section className="hero">
        <h1>Are these reviews real?</h1>
        <ScanForm loading={analyzing} onSubmit={analyze} />
        {analyzeError && <p className="error" role="alert">{analyzeError}</p>}
      </section>

      {analyzing && <ReportSkeleton />}

      {!analyzing && result && analysis && (
        <article className="report" data-testid="analysis-result" aria-live="polite">
          <p className="receipt-kicker">Review Authenticity Receipt</p>
          <Verdict data={analysis} elapsedMs={elapsedMs} flagged={flagged} />
          {result.reviews.length > 0 && <ReviewStrip reviews={result.reviews} onSelect={setSelected} />}
          <div className="report-grid">
            {result.recommendation?.breakdown && (
              <ScoreBreakdown breakdown={result.recommendation.breakdown} total={result.recommendation.overall_score} />
            )}
            <Insights insights={result.recommendation?.insights ?? []} />
          </div>
          <ReviewList key={result.product_name} reviews={result.reviews} selected={selected} />
          <span className="barcode barcode--footer" aria-hidden="true" />
        </article>
      )}

      <div className="tools">
        <ClassifyPanel />
        <RecentProducts
          products={products}
          loading={productsLoading}
          error={productsError}
          onOpen={analyze}
          onRefresh={refreshProducts}
        />
      </div>

      <footer className="colophon">BERT classifier · gRPC microservices · Redis + MongoDB</footer>
    </div>
  )
}
