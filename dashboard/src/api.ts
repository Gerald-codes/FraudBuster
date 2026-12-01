// Typed client for the FraudBuster gateway's JSON API (flask-app/app_grpc.py).

export type Classification = 'Original' | 'Machine-generated' | 'Unknown' | string

export interface Review {
  reviewer_name?: string
  review_text: string
  classification?: Classification
  relevance_score?: number
}

export interface ScoreBreakdown {
  authenticity: number
  relevance: number
  rating: number
  volume: number
  max_points: { authenticity: number; relevance: number; rating: number; volume: number }
  volume_boost?: number
  confidence_multiplier?: number
}

export interface Recommendation {
  recommendation?: string
  action?: string
  overall_score?: number
  confidence?: string | number
  message?: string
  insights?: string[]
  adjustments?: string[]
  risk_level?: { level?: string; icon?: string }
  breakdown?: ScoreBreakdown
}

export interface AnalysisResult {
  product_name: string
  authentic_reviews_score: number
  relevance_score: number
  average_rating?: number
  total_reviews?: number
  reviews: Review[]
  recommendation?: Recommendation
}

export type ResultSource = 'cache' | 'database' | 'fresh'

export interface AnalyzeResponse {
  source: ResultSource
  result: AnalysisResult
}

export interface ProductSummary {
  url: string
  product_name: string | null
  authentic_reviews_score: number | null
  relevance_score: number | null
  average_rating: number | null
  total_reviews: number | null
  review_count: number
  recommendation: string | null
  overall_score: number | null
  risk_level: string | null
}

export interface ClassifyResponse {
  classification: Classification
  confidence: number
}

export class ApiError extends Error {
  readonly status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(path, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...init?.headers },
    })
  } catch {
    throw new ApiError("Can't reach the FraudBuster gateway. Is it running?", 0)
  }
  const body = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new ApiError(body.error ?? `Request failed (${res.status})`, res.status)
  }
  return body as T
}

export const api = {
  analyze: (url: string) =>
    request<AnalyzeResponse>('/api/analyze', { method: 'POST', body: JSON.stringify({ url }) }),
  products: () => request<{ products: ProductSummary[] }>('/api/products'),
  classify: (text: string) =>
    request<ClassifyResponse>('/api/classify', { method: 'POST', body: JSON.stringify({ text }) }),
}
