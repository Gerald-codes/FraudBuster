// =============================================================================
// FraudBuster load test, split by code path.
//
// The original load-test.js cycles 12 product URLs, so after the first pass
// almost every request is a Redis cache hit. That's a valid measurement, but
// only of the cache. This script measures each path separately so the numbers
// say what they actually mean:
//
//   cache_hits     Analyses of already-cached products  -> Redis read latency
//   bert_classify  Single reviews sent to /api/classify -> BERT model latency
//   cold_analysis  Uncached products (opt-in, COLD=1)   -> scrape + full scoring
//
// Usage:
//   k6 run test/load-test-scenarios.js
//   k6 run -e BASE_URL=http://localhost:5000 test/load-test-scenarios.js
//   k6 run -e COLD=1 test/load-test-scenarios.js   # costs ScraperAPI credits
//
// Watch it live in Grafana (http://localhost:3000) while it runs.
// =============================================================================
import http from 'k6/http';
import { check, sleep } from 'k6';
import { Trend, Rate } from 'k6/metrics';

const BASE_URL = __ENV.BASE_URL || 'http://localhost:5000';
const RUN_COLD = __ENV.COLD === '1';

// Products used for the cache scenario. setup() analyses each one first so
// the scenario really measures cache hits.
const CACHED_PRODUCTS = [
  'https://www.amazon.sg/Sony-WH-CH720N-Canceling-Headphones-Microphone/dp/B0BS1QCFHX/',
  'https://www.amazon.sg/Apple-MXP63ZA-A-AirPods-4/dp/B0DGJ2X3QV/',
  'https://www.amazon.sg/Anker-Portable-Charger-Retractable-Flight-Approved/dp/B0DCBB2YTR/',
  'https://www.amazon.sg/UGREEN-Charger-Adapter-Compatible-Galaxy/dp/B0913BHL7V',
];

// Products for the cold path. Each fresh analysis calls ScraperAPI, so keep
// this list short and only run it when you mean to.
const COLD_PRODUCTS = [
  'https://www.amazon.sg/Canon-Products-2996C002-CanoScan-Scanner/dp/B07G5YBS1W',
  'https://www.amazon.sg/Franklin-Sports-Pro-Pickleball-Paddle/dp/B0F9WH1VZY',
  'https://www.amazon.sg/Logitech-Programmable-Backlighting-Bluetooth-Rechargeable/dp/B0C6K19YBH',
];

const SAMPLE_REVIEWS = [
  'Battery easily lasts a week of commuting and the noise cancelling is better than I expected for the price.',
  'This product is amazing. I highly recommend this product to everyone. Five stars, great quality, great value.',
  'Arrived a day late and the box was dented, but the charger itself works fine with my Pixel and iPad.',
  'Excellent product with excellent features. It meets all my needs and exceeds my expectations in every way.',
  'Took a while to pair with my laptop. Sound is a little bass-heavy, which I fixed in the EQ app.',
  'Good. Nice. Works as described. Would buy again. Recommended for anyone looking for this kind of item.',
];

const cacheLatency = new Trend('fb_cache_hit_duration', true);
const bertLatency = new Trend('fb_bert_classify_duration', true);
const coldLatency = new Trend('fb_cold_analysis_duration', true);
const servedFromCache = new Rate('fb_served_from_cache');

const JSON_HEADERS = { headers: { 'Content-Type': 'application/json' } };

const scenarios = {
  cache_hits: {
    executor: 'ramping-arrival-rate',
    exec: 'cacheHits',
    startRate: 10,
    timeUnit: '1s',
    preAllocatedVUs: 50,
    maxVUs: 200,
    stages: [
      { duration: '30s', target: 50 },
      { duration: '2m', target: 100 },
      { duration: '30s', target: 0 },
    ],
  },
  bert_classify: {
    executor: 'ramping-vus',
    exec: 'bertClassify',
    startVUs: 1,
    stages: [
      { duration: '30s', target: 5 },
      { duration: '2m', target: 20 },
      { duration: '30s', target: 0 },
    ],
  },
};

if (RUN_COLD) {
  scenarios.cold_analysis = {
    executor: 'per-vu-iterations',
    exec: 'coldAnalysis',
    vus: 1,
    iterations: COLD_PRODUCTS.length,
    maxDuration: '10m',
  };
}

export const options = {
  scenarios,
  thresholds: {
    // Cache hits should stay fast even at 100 req/s.
    'fb_cache_hit_duration': ['p(95)<100'],
    'fb_served_from_cache': ['rate>0.99'],
    // BERT on CPU is slower; this is the number to watch while the HPA scales.
    'fb_bert_classify_duration': ['p(95)<2000'],
    'http_req_failed{scenario:cache_hits}': ['rate<0.01'],
    'http_req_failed{scenario:bert_classify}': ['rate<0.02'],
  },
};

export function setup() {
  // Warm the cache so cache_hits measures what it says.
  for (const url of CACHED_PRODUCTS) {
    const res = http.post(`${BASE_URL}/api/analyze`, JSON.stringify({ url }), { ...JSON_HEADERS, timeout: '180s' });
    if (res.status !== 200) {
      console.warn(`Warm-up failed for ${url}: ${res.status} ${res.body}`);
    }
  }
}

export function cacheHits() {
  const url = CACHED_PRODUCTS[Math.floor(Math.random() * CACHED_PRODUCTS.length)];
  const res = http.post(`${BASE_URL}/api/analyze`, JSON.stringify({ url }), JSON_HEADERS);
  const ok = check(res, { 'cache: status 200': (r) => r.status === 200 });
  if (ok) {
    servedFromCache.add(res.json('source') === 'cache');
    cacheLatency.add(res.timings.duration);
  }
}

export function bertClassify() {
  const text = SAMPLE_REVIEWS[Math.floor(Math.random() * SAMPLE_REVIEWS.length)];
  const res = http.post(`${BASE_URL}/api/classify`, JSON.stringify({ text }), { ...JSON_HEADERS, timeout: '30s' });
  const ok = check(res, {
    'bert: status 200': (r) => r.status === 200,
    'bert: has classification': (r) => r.status === 200 && !!r.json('classification'),
  });
  if (ok) bertLatency.add(res.timings.duration);
  sleep(0.5);
}

export function coldAnalysis() {
  const url = COLD_PRODUCTS[__ITER % COLD_PRODUCTS.length];
  const res = http.post(`${BASE_URL}/api/analyze`, JSON.stringify({ url }), { ...JSON_HEADERS, timeout: '180s' });
  const ok = check(res, { 'cold: status 200': (r) => r.status === 200 });
  if (ok) {
    coldLatency.add(res.timings.duration);
    if (res.json('source') !== 'fresh') {
      console.warn(`${url} was served from ${res.json('source')}, not a fresh scrape. Clear Redis/Mongo for a true cold run.`);
    }
  }
}

function line(name, metric) {
  if (!metric) return `  ${name.padEnd(22)} not run`;
  const v = metric.values;
  const f = (ms) => (ms >= 1000 ? `${(ms / 1000).toFixed(2)} s` : `${ms.toFixed(1)} ms`);
  return `  ${name.padEnd(22)} p50 ${f(v.med).padStart(9)}   p95 ${f(v['p(95)']).padStart(9)}   max ${f(v.max).padStart(9)}`;
}

export function handleSummary(data) {
  const m = data.metrics;
  const text = [
    '',
    'FraudBuster latency by code path',
    '--------------------------------',
    line('Redis cache hit', m.fb_cache_hit_duration),
    line('BERT classify', m.fb_bert_classify_duration),
    line('Cold scrape + score', m.fb_cold_analysis_duration),
    '',
    `  Served from cache: ${m.fb_served_from_cache ? (m.fb_served_from_cache.values.rate * 100).toFixed(2) + '%' : 'n/a'}`,
    `  Failed requests:   ${(m.http_req_failed.values.rate * 100).toFixed(2)}% of ${m.http_reqs.values.count} requests`,
    '',
  ].join('\n');
  return {
    stdout: text,
    'scenario-summary.json': JSON.stringify(data, null, 2),
  };
}
