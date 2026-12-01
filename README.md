# FraudBuster - Fraud Detection & Review Analysis System

A cloud-distributed microservices system for detecting fraudulent and bot-generated product reviews using machine learning models, gRPC communication, and distributed caching.

## 📋 Overview

FraudBuster analyzes Amazon product reviews to identify generic, bot-generated, and fraudulent reviews using pretrained BERT models. The system features a microservices architecture with 6 custom services communicating via gRPC, backed by Redis caching and MongoDB persistence.

> **Credits:** FraudBuster was built by Group 09 for CSC3104 Cloud and Distributed Computing at the Singapore Institute of Technology (Nov 2025). Gerald Tan later extended it with the React dashboard, JSON API, Prometheus/Grafana observability, split-path load testing, and automated tests and CI described in [Extensions](#-extensions-dashboard-observability-and-testing).

![FraudBuster dashboard](docs/dashboard.png)

## 🏗️ Architecture

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/architecture.svg">
  <img alt="FraudBuster architecture: browser to React dashboard to Flask gateway, fanning out to four gRPC microservices, Redis, MongoDB, ScraperAPI, and a Prometheus/Grafana observability stack" src="docs/architecture.svg">
</picture>

The gateway is the only thing the dashboard talks to. It reads Redis first, then MongoDB, then falls back to a live scrape + classification pass, caching the result as it goes. The scheduler calls the same four gRPC services independently, on a schedule, to keep already-analysed products fresh.

**Microservices:**
- `dashboard` - React + TypeScript dashboard served by nginx (Port 8080)
- `flask-app` - API gateway: JSON API and Prometheus metrics (Port 5000)
- `review-classifier` - ML-powered review classification using BERT (Port 50051)
- `relevance-scorer` - Review relevance scoring service (Port 50052)
- `scraper` - Amazon product review scraper (Port 50053)
- `mongo-store` - gRPC database writer service (Port 50054)
- `scheduler` - Background task orchestrator

**Infrastructure:**
- Redis - Distributed cache layer (Port 6379)
- MongoDB 7 - Persistent data storage (Port 27017)
- Prometheus - Metrics scraped from the gateway (Port 9090)
- Grafana - Pre-provisioned FraudBuster dashboard (Port 3000)

**Communication:** All microservices communicate via gRPC with Protocol Buffers

## 📁 Project Structure

```
.
├── .github/workflows/ci.yml    # CI: pytest, lint/build, Playwright E2E, Docker builds
├── dashboard/                  # React + TypeScript dashboard (Vite, Playwright E2E tests)
├── dataset/                    # Training dataset for review-classifier model
├── docs/                       # Screenshots and past load-test results
├── flask-app/                  # API Gateway microservice (+ metrics.py, tests/)
├── k8s/                        # Kubernetes deployment files (+ observability.yaml)
│   ├── run_fraudbuster(win).bat    # Windows deployment script
│   └── run_fraudBuster(mac).sh     # Mac/Linux deployment script
├── mongo-store/                # Database writer microservice
├── observability/              # Prometheus config + Grafana provisioning and dashboard
├── protos/                     # gRPC Protocol Buffer definitions
├── relevance-scorer/           # Review scoring microservice
├── review-classifier/          # ML classification microservice
├── scheduler/                  # Task orchestration microservice
├── scraper/                    # Web scraping microservice
├── test/                       # k6 load tests
├── docker-compose.yml          # Docker Compose configuration
└── README.md                   # This file
```

## 🚀 Quick Start

### Prerequisites

- Docker Desktop (version 20.10+)
- Docker Compose (version 2.0+)
- (Optional) Minikube + kubectl for Kubernetes deployment

### Installation

1. **Clone the repository:**
   ```bash
   git clone <repository-url>
   cd <repository-folder>
   ```

2. **Set your ScraperAPI key:**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and set `SCRAPER_API_KEY` (free plan at [scraperapi.com](https://www.scraperapi.com/)). The scraper service won't start without it — `docker compose up` fails fast if the key is missing.

3. **Pull all service images from Docker Hub:**
   ```bash
   docker compose pull
   ```
   *Wait time: ~2-5 minutes depending on internet speed*

4. **Start all services:**
   ```bash
   docker compose up --build
   ```
   *Services will initialize in ~30 seconds*

5. **Verify all containers are running:**
   ```bash
   docker ps
   ```
   *Expected: 11 running containers*

6. **Access the application:**

   | What | URL |
   |---|---|
   | React dashboard | http://localhost:8080 |
   | JSON API | http://localhost:5000 |
   | Grafana (anonymous viewer) | http://localhost:3000 |
   | Prometheus | http://localhost:9090 |

### Basic Commands

**View logs:**
```bash
docker compose logs -f <service-name>
# Example: docker compose logs -f flask-app
```

**Restart a specific service:**
```bash
docker compose restart <service-name>
```

**Stop all services:**
```bash
docker compose down
```

**Update to latest images:**
```bash
docker compose pull
docker compose up -d --force-recreate
```

## ☸️ Kubernetes Deployment (Alternative)

For Kubernetes/Minikube deployment:

1. **Ensure Minikube is running:**
   ```bash
   minikube start
   ```

2. **Navigate to k8s folder:**
   ```bash
   cd k8s
   ```

3. **Run the deployment script:**

   **Windows:**
   ```bash
   run_fraudbuster(win).bat
   ```

   **Mac/Linux:**
   ```bash
   chmod +x run_fraudBuster(mac).sh
   ./run_fraudBuster(mac).sh
   ```

4. **Check pod status:**
   ```bash
   kubectl get pods -w
   ```
   *Wait until all pods show STATUS: Running*

5. **Access the service:**
   ```bash
   minikube service flask-app-service
   ```

## ✨ Extensions: dashboard, observability and testing

These were added after the coursework submission.

### React + TypeScript dashboard (`dashboard/`)
The only UI. React 19 + TypeScript, built with Vite and served by nginx. Charts are hand-built SVG, with no charting library.

- **Verdict:** BUY / CONSIDER / CAUTION / AVOID with the overall score and risk level, plus where the result came from (Redis, MongoDB or a fresh scrape + BERT run) and how long it took
- **Review strip:** one bar per review, coloured by classification and sized by relevance to the product's features. Hover for the review, click to jump to it. The two colours are a colour-blind-safe pair, checked in light and dark mode
- **Score breakdown:** points earned out of the maximum for authenticity, relevance, rating and volume
- **What stood out:** the recommendation engine's insights, with status icons
- **Reviews:** quoted in full, with a filter for flagged ones
- **Test one review:** run any text through the classifier
- **Recently checked:** reopen a cached product in one click
- Responsive down to phone width, dark mode, keyboard focus states, reduced-motion support

Run it on its own against a gateway on port 5000:
```bash
cd dashboard
npm install
npm run dev        # http://localhost:5173, proxies /api to http://localhost:5000
```

### JSON API (`flask-app/app_grpc.py`)
Every request goes through one analysis flow (`analyze_product`): Redis cache, then MongoDB, then a fresh scrape and classification. The original Jinja page has been retired; the React dashboard is the only UI.

| Method | Path | Body | Returns |
|---|---|---|---|
| `POST` | `/api/analyze` | `{"url": "https://www.amazon.sg/.../dp/ASIN"}` | `{"source": "cache" \| "database" \| "fresh", "result": {...}}` |
| `GET` | `/api/products` | | Recently analysed products (from Redis) |
| `POST` | `/api/classify` | `{"text": "review text"}` | `{"classification": "...", "confidence": 0.97}` |
| `GET` | `/metrics` | | Prometheus metrics |

### Observability (`observability/`, `k8s/observability.yaml`)
The gateway exports Prometheus metrics (`flask-app/metrics.py`):

- `fraudbuster_http_request_duration_seconds`: request latency histogram per endpoint
- `fraudbuster_analysis_duration_seconds{source}`: analysis latency split by cache, database or fresh scrape
- `fraudbuster_grpc_call_duration_seconds{service}`: latency of each downstream gRPC call
- `fraudbuster_http_requests_total`, `fraudbuster_grpc_errors_total`, `fraudbuster_analysis_total`

Grafana starts with a provisioned **FraudBuster Gateway** dashboard: request rate, p50/p95/p99 latency, 5xx error rate, cache hit ratio, analysis latency by source, per-service gRPC latency, and the number of gateway pods being scraped (which tracks HPA scale-out on Kubernetes).

On Kubernetes, after the main deploy script:
```bash
cd k8s
./deploy-observability.sh
kubectl port-forward -n fraud-buster svc/grafana 3000:3000
```
Prometheus discovers flask-app pods through the Kubernetes API, so new pods are scraped as soon as the HPA adds them.

### Load testing by code path (`test/load-test-scenarios.js`)
The original `test/load-test.js` cycles through 12 product URLs, so after the first pass nearly every request is a Redis cache hit. The new k6 script measures each path separately:

| Scenario | What it measures | Load |
|---|---|---|
| `cache_hits` | Analyses of pre-warmed products (Redis) | ramps to 100 req/s |
| `bert_classify` | `/api/classify` (BERT inference) | ramps to 20 VUs |
| `cold_analysis` | Uncached products: scrape + full scoring | opt-in, 3 requests |

```bash
k6 run -e BASE_URL=http://localhost:5000 test/load-test-scenarios.js
k6 run -e BASE_URL=http://localhost:5000 -e COLD=1 test/load-test-scenarios.js   # uses ScraperAPI credits
```
It prints p50/p95/max latency per path. Run it with Grafana open to watch latency and autoscaling live.

### Automated tests and CI
- **Gateway API tests** (`flask-app/tests/`, pytest): fresh vs cached analysis, input validation, scraper failure handling and the `/metrics` output. Redis and every gRPC service are mocked, so no Docker is needed.
- **End-to-end tests** (`dashboard/e2e/`, Playwright): analysing a product, the flagged filter, error messages, single-review classification and the recent products table, with the API mocked.
- **GitHub Actions** (`.github/workflows/ci.yml`) runs pytest, lint, the dashboard build, Playwright and Docker image builds on every push and pull request.

```bash
cd flask-app && pip install -r requirements-flask.txt pytest && python -m pytest -v tests
cd dashboard && npm ci && npx playwright install chromium && npm run test:e2e
```

## 🧪 Testing

See [Automated tests and CI](#automated-tests-and-ci) and [Load testing by code path](#load-testing-by-code-path-testload-test-scenariosjs) above. Results from the original coursework load test (Nov 2025) are kept in `docs/load-test-results/2025-11-coursework/`.

## 🛠️ Built With

- **Frontend:** React 19, TypeScript, Vite, nginx
- **Backend:** Flask, Python 3.10+
- **ML Models:** BERT (Pretrained Transformers)
- **Communication:** gRPC, Protocol Buffers
- **Databases:** MongoDB 7, Redis
- **Orchestration:** Docker Compose, Kubernetes (HPA autoscaling)
- **Observability:** Prometheus, Grafana
- **Testing:** pytest, Playwright, k6, GitHub Actions
- **Container Registry:** Docker Hub

## 📦 Docker Images

Every image is built for **linux/amd64** (Windows, Intel Macs) and **linux/arm64** (Apple Silicon), so the same tags run natively on both.

| Image | Built from |
|---|---|
| `gerald031313/flask-app` | `flask-app/Dockerfile` |
| `gerald031313/dashboard` | `dashboard/Dockerfile` |
| `gerald031313/review-classifier` | `review-classifier/Dockerfile` |
| `gerald031313/relevance-scorer` | `relevance-scorer/Dockerfile` |
| `gerald031313/scraper` | `scraper/Dockerfile` |
| `gerald031313/mongo-store` | `mongo-store/Dockerfile` |
| `gerald031313/scheduler` | `scheduler/Dockerfile` |

Images: https://hub.docker.com/u/gerald031313

**Publishing.** The `Publish images` GitHub Actions workflow builds and pushes all of them on every push to `main` (and as `vX.Y.Z` on version tags). To build and push from your own machine instead (macOS or Windows, same commands):

```bash
docker buildx create --name fraudbuster --use   # once per machine
docker login                                     # as gerald031313
docker buildx bake --push                        # all images, both platforms
docker buildx bake --push flask-app dashboard    # or just some
```

**The BERT model.** The fine-tuned weights aren't in git (they're too large). `review-classifier/Dockerfile` copies them out of an existing review-classifier image set by `MODEL_IMAGE` (default: the original team image, `caffeinatedkong/review-classifier`). If `review-classifier/review_classifier_model/` exists locally, that copy is used instead.

## 🔧 Configuration

All services are pre-configured via `docker-compose.yml`. No manual configuration required for basic deployment.

**Environment Variables:**
- `PYTHONUNBUFFERED=1` - Real-time Python logging
- Service hostnames auto-configured via Docker network

## 📊 Service Ports

| Service            | Port  | Protocol |
|--------------------|-------|----------|
| dashboard          | 8080  | HTTP     |
| flask-app          | 5000  | HTTP     |
| review-classifier  | 50051 | gRPC     |
| relevance-scorer   | 50052 | gRPC     |
| scraper            | 50053 | gRPC     |
| mongo-store        | 50054 | gRPC     |
| redis              | 6379  | TCP      |
| mongo              | 27017 | TCP      |
| prometheus         | 9090  | HTTP     |
| grafana            | 3000  | HTTP     |

## 🐛 Troubleshooting

**Port conflicts:**
```bash
# Check if ports are in use
netstat -an | findstr "5000"

```

**Services not starting:**
```bash
# Check service logs
docker compose logs <service-name>

```

**Old cached images:**
```bash
docker compose down
docker rmi -f gerald031313/<service-name>:latest
docker compose pull
docker compose up -d
```

## 📝 Project Information

**Course:** CSC3104 - Cloud and Distributed Computing  
**Institution:** Singapore Institute of Technology  
**Submission Date:** November 16, 2025

## 👥 Contributors

Group 09 - FraudBuster Team (original system)

Gerald Tan - dashboard, JSON API, observability, load-test scenarios, tests and CI (extensions)

## 📄 License

This project is submitted as part of academic coursework.

