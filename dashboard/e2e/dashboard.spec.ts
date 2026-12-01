import { expect, test } from '@playwright/test'
import { analysis, longAnalysis, mockApi, PRODUCT_URL, products } from './fixtures'

async function checkProduct(page: import('@playwright/test').Page) {
  await page.getByLabel('Amazon product URL').fill(PRODUCT_URL)
  await page.getByRole('button', { name: 'Check reviews' }).click()
}

test('checks a product and shows the verdict, chart, breakdown and reviews', async ({ page }) => {
  await mockApi(page)
  await page.goto('/')
  await checkProduct(page)

  const report = page.getByTestId('analysis-result')
  await expect(report.getByRole('heading', { name: analysis.result.product_name })).toBeVisible()
  await expect(page.getByTestId('verdict-stamp')).toContainText('CONSIDER')
  await expect(page.getByTestId('verdict-stamp')).toContainText('59/100')
  await expect(page.getByTestId('result-source')).toContainText('Freshly scraped and classified')
  await expect(report).toContainText('1 of 3 reviews flagged as machine-written')

  await expect(page.getByTestId('review-strip').locator('path.bar')).toHaveCount(3)
  await expect(page.getByTestId('review-strip').locator('path.series-flagged')).toHaveCount(1)

  const breakdown = page.getByTestId('score-breakdown')
  await expect(breakdown.getByRole('row', { name: /Genuine reviews/ })).toContainText('22.7 / 40')
  await expect(breakdown).toContainText('58.5 / 100')
  await expect(report).toContainText('Scaled to 85%')

  await expect(report.getByRole('img', { name: 'Warning' })).toHaveCount(1)
  await expect(report.getByRole('img', { name: 'Good' })).toHaveCount(1)
  await expect(page.getByTestId('review-list').locator('li')).toHaveCount(3)
})

test('hovering a bar shows that review in a tooltip', async ({ page }) => {
  await mockApi(page)
  await page.goto('/')
  await checkProduct(page)

  await page.getByTestId('review-strip').locator('rect.hit').nth(2).hover()
  const tip = page.locator('.tooltip')
  await expect(tip).toContainText('Bot42')
  await expect(tip).toContainText('Machine-written')
})

test('clicking a bar highlights that review', async ({ page }) => {
  await mockApi(page)
  await page.goto('/')
  await checkProduct(page)

  await page.getByTestId('review-strip').locator('rect.hit').nth(1).click()
  await expect(page.locator('#review-1')).toHaveClass(/is-selected/)
})

test('flagged filter shows only machine-written reviews', async ({ page }) => {
  await mockApi(page)
  await page.goto('/')
  await checkProduct(page)

  await page.getByRole('tab', { name: 'Flagged 1' }).click()
  const items = page.getByTestId('review-list').locator('li')
  await expect(items).toHaveCount(1)
  await expect(items.first()).toContainText('Bot42')
})

test('long review lists are collapsed until expanded', async ({ page }) => {
  await mockApi(page, { analyzeBody: longAnalysis })
  await page.goto('/')
  await checkProduct(page)

  const items = page.getByTestId('review-list').locator('li')
  await expect(items).toHaveCount(8)
  await page.getByRole('button', { name: 'Show all 14 reviews' }).click()
  await expect(items).toHaveCount(14)
})

test('shows the gateway error message when the check fails', async ({ page }) => {
  await mockApi(page, {
    analyzeStatus: 502,
    analyzeBody: { error: "We couldn't fetch that product from Amazon." },
  })
  await page.goto('/')
  await checkProduct(page)

  await expect(page.getByRole('alert')).toContainText("We couldn't fetch that product from Amazon.")
  await expect(page.getByTestId('analysis-result')).toHaveCount(0)
})

test('classifies a single pasted review', async ({ page }) => {
  await mockApi(page)
  await page.goto('/')

  const button = page.getByRole('button', { name: 'Classify review' })
  await expect(button).toBeDisabled()
  await page.getByLabel('Review text').fill('Amazing product highly recommend five stars.')
  await button.click()

  await expect(page.getByTestId('classify-result')).toContainText('Machine-written')
  await expect(page.getByTestId('classify-result')).toContainText('97.3% confidence')
})

test('recently checked products open their results', async ({ page }) => {
  await mockApi(page, { productsBody: products })
  await page.goto('/')

  const table = page.getByTestId('recent-products')
  await expect(table).toContainText('67%')
  await expect(table).toContainText('CONSIDER')
  await table.getByRole('button', { name: products.products[0].product_name }).click()
  await expect(page.getByTestId('analysis-result')).toBeVisible()
})

test('shows an empty state when nothing has been checked', async ({ page }) => {
  await mockApi(page)
  await page.goto('/')
  await expect(page.getByText('Nothing checked yet')).toBeVisible()
})
