import type { Page, Route } from '@playwright/test'

export const PRODUCT_URL = 'https://www.amazon.sg/Sony-WH-CH720N/dp/B0BS1QCFHX/'

export const analysis = {
  source: 'fresh',
  result: {
    product_name: 'Sony WH-CH720N Noise Cancelling Headphones',
    authentic_reviews_score: 66.67,
    relevance_score: 48.2,
    average_rating: 4.4,
    total_reviews: 1280,
    recommendation: {
      recommendation: 'CONSIDER',
      overall_score: 58.5,
      risk_level: { level: 'MEDIUM', icon: '⚠️' },
      insights: ['⚠️ Moderate authenticity: 66.7% of analyzed reviews', '✅ Good Amazon rating: 4.4★'],
      breakdown: {
        authenticity: 22.7,
        relevance: 12.3,
        rating: 17.0,
        volume: 6.5,
        max_points: { authenticity: 40, relevance: 30, rating: 20, volume: 10 },
        confidence_multiplier: 0.85,
      },
    },
    reviews: [
      { reviewer_name: 'Mei', review_text: 'Battery lasts a full week of commuting.', classification: 'Original', relevance_score: 72 },
      { reviewer_name: 'Raj', review_text: 'Comfortable, but the case feels cheap.', classification: 'Original', relevance_score: 55 },
      { reviewer_name: 'Bot42', review_text: 'Amazing product highly recommend five stars great quality.', classification: 'Machine-generated', relevance_score: 12 },
    ],
  },
}

export const products = {
  products: [
    {
      url: PRODUCT_URL,
      product_name: 'Sony WH-CH720N Noise Cancelling Headphones',
      authentic_reviews_score: 66.67,
      relevance_score: 48.2,
      average_rating: 4.4,
      total_reviews: 1280,
      review_count: 3,
      recommendation: 'CONSIDER',
      overall_score: 58.5,
      risk_level: 'MEDIUM',
    },
  ],
}

function json(route: Route, body: unknown, status = 200) {
  return route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
}

/** A product with many reviews, to exercise the collapsed list. */
export const longAnalysis = {
  ...analysis,
  source: 'cache',
  result: {
    ...analysis.result,
    reviews: Array.from({ length: 14 }, (_, i) => ({
      reviewer_name: `Reviewer ${i + 1}`,
      review_text: `Review number ${i + 1} about the battery and fit.`,
      classification: i % 4 === 3 ? 'Machine-generated' : 'Original',
      relevance_score: 20 + i * 5,
    })),
  },
}

/** Mock the gateway. Pass overrides to simulate errors. */
export async function mockApi(
  page: Page,
  opts: { analyzeStatus?: number; analyzeBody?: unknown; productsBody?: unknown; classifyBody?: unknown } = {},
) {
  await page.route('**/api/products', (r) => json(r, opts.productsBody ?? { products: [] }))
  await page.route('**/api/analyze', (r) => json(r, opts.analyzeBody ?? analysis, opts.analyzeStatus ?? 200))
  await page.route('**/api/classify', (r) =>
    json(r, opts.classifyBody ?? { classification: 'Machine-generated', confidence: 0.9731 }),
  )
}
