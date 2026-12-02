# FraudBuster - Fraud Detection & Review Analysis System

A cloud-distributed microservices system for detecting fraudulent and bot-generated product reviews using machine learning models, gRPC communication, and distributed caching.

## 📋 Overview

FraudBuster analyzes Amazon product reviews to identify generic, bot-generated, and fraudulent reviews using a fine-tuned BERT model. The system features a microservices architecture with 6 custom services communicating via gRPC, backed by Redis caching and MongoDB persistence.

> **Credits:** FraudBuster was built by Group 09 for CSC3104 Cloud and Distributed Computing at the Singapore Institute of Technology (Nov 2025). Gerald Tan later extended it with the React dashboard, JSON API, Prometheus/Grafana observability, split-path load testing, and automated tests and CI described in [Extensions](#-extensions-dashboard-observability-and-testing).

![FraudBuster dashboard showing a product result laid out like a printed receipt](docs/dashboard.png)

*Shown with sample data. Also see [dark mode](docs/dashboard-dark.png) and [mobile](docs/dashboard-mobile.png).*

## 🏗️ Architecture

![Architecture: the browser loads the React dashboard, which calls the Flask gateway. The gateway uses Redis and four gRPC services, backed by MongoDB and ScraperAPI. Prometheus and Grafana monitor the gateway.](docs/architecture.svg)

The gateway is the only thing the dashboard talks to. It reads Redis first, then MongoDB, then falls back to a live scrape + classification pass, caching the result as it goes. Stored results older than 8 hours are scraped again.

The scheduler uses the same four gRPC services to refresh a fixed list of 4 products, then updates MongoDB and Redis. It runs once each time the Compose stack starts, and daily at midnight (Singapore time) on Kubernetes.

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

**Communication:** The dashboard calls the gateway over HTTP/JSON. The gateway and scheduler call the other services over gRPC with Protocol Buffers.

## 📁 Project Structure

```
.
├── .github/workflows/          # ci.yml (tests, builds) and publish-images.yml (Docker Hub)
├── dashboard/                  # React + TypeScript dashboard (Vite, Playwright E2E tests)
├── dataset/                    # Training dataset for review-classifier model
├── docs/                       # Architecture diagram, screenshots, past load-test results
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
├── .env.example                # Template for .env (ScraperAPI key)
├── docker-bake.hcl             # Multi-platform image builds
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
   git clone https://github.com/Gerald-codes/FraudBuster.git
   cd FraudBuster
   ```

2. **Set your ScraperAPI key:**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and set `SCRAPER_API_KEY` (free plan at [scraperapi.com](https://www.scraperapi.com/)). `docker compose` refuses to start without it.

   > Each start runs the scheduler, which scrapes 4 products and uses ScraperAPI credits.

3. **Build and start all services:**
   ```bash
   docker compose up --build -d
   ```
   *The first build takes several minutes, because it downloads the BERT model and Python packages.*

4. **Check the containers:**
   ```bash
   docker compose ps -a
   ```
   *Expected: 10 running. The `scheduler` container exits once its refresh finishes.*

5. **Access the application:**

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

**Update to the latest code:**
```bash
git pull
docker compose up --build -d
```

## ☸️ Kubernetes Deployment (Alternative)

You need Minikube, kubectl and a `.env` file with your ScraperAPI key (see step 2 above). The cluster pulls the `gerald031313/*` images from Docker Hub, so [publish them](#-docker-images) first.

1. **Run the deployment script.** It starts Minikube, enables the ingress and metrics add-ons, and deploys everything.

   **Windows (Command Prompt):**
   ```bat
   cd k8s
   "run_fraudbuster(win).bat"
   ```
   > ⚠️ This script first runs `minikube delete --all --purge` and prunes stopped containers and dangling images. Don't use it if you have other Minikube clusters you want to keep.

   **Mac/Linux:**
   ```bash
   cd k8s
   "./run_fraudBuster(mac).sh"
   ```

2. **Start the tunnel when the script asks for it**, in a second terminal (as administrator on Windows):
   ```bash
   minikube tunnel
   ```

3. **Check the pods:**
   ```bash
   kubectl get pods -n fraud-buster
   ```

4. **Open the dashboard** at http://fraudbuster.local. The script adds this name to your hosts file.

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
- Loading skeletons while a product is being checked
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

Run them from the project root. Use Python 3.10 or 3.11 for the gateway tests, because the pinned `scikit-learn` has no wheels for the newest Python versions.

```bash
(cd flask-app && pip install -r requirements-flask.txt pytest && python -m pytest -v tests)
(cd dashboard && npm ci && npx playwright install chromium && npm run test:e2e)
```

## 🧪 Testing

See [Automated tests and CI](#automated-tests-and-ci) and [Load testing by code path](#load-testing-by-code-path-testload-test-scenariosjs) above. Results from the original coursework load test (Nov 2025) are kept in `docs/load-test-results/2025-11-coursework/`.

## 🛠️ Built With

- **Frontend:** React 19, TypeScript, Vite, nginx
- **Backend:** Flask, Python 3.10+
- **ML Models:** BERT (fine-tuned, Hugging Face Transformers)
- **Communication:** gRPC, Protocol Buffers
- **Databases:** MongoDB 7, Redis
- **Orchestration:** Docker Compose, Kubernetes (HPA autoscaling)
- **Observability:** Prometheus, Grafana
- **Testing:** pytest, Playwright, k6, GitHub Actions
- **Container Registry:** Docker Hub

## 📦 Docker Images

`docker-bake.hcl` builds every image for **linux/amd64** (Windows, Intel Macs) and **linux/arm64** (Apple Silicon), so the same tags run natively on both.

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

**Publishing.** The `Publish images` GitHub Actions workflow builds and pushes all of them on every push to `main` (and as `vX.Y.Z` on version tags). It needs two repository secrets: `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN`. To build and push from your own machine instead (macOS or Windows, same commands):

```bash
docker buildx create --name fraudbuster --use   # once per machine
docker login                                     # as gerald031313
docker buildx bake --push                        # all images, both platforms
docker buildx bake --push flask-app dashboard    # or just some
```

**The BERT model.** The fine-tuned weights aren't in git (they're too large). `review-classifier/Dockerfile` copies them out of an existing review-classifier image set by `MODEL_IMAGE` (default: the original team image, `caffeinatedkong/review-classifier`). If `review-classifier/review_classifier_model/` exists locally, that copy is used instead.

## 🔧 Configuration

The only setting you need to provide is `SCRAPER_API_KEY` in `.env`. Everything else is set in `docker-compose.yml`.

**Environment Variables:**
- `SCRAPER_API_KEY` (required) - ScraperAPI key used by the scraper
- `MODEL_IMAGE` (optional) - Image the BERT weights are copied from at build time
- Service hosts and ports (`REDIS_HOST`, `REVIEW_SERVICE_HOST`, ...) are already set for the Docker network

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
# Windows
netstat -ano | findstr "5000"

# macOS / Linux
lsof -i :5000
```

**Services not starting:**
```bash
# Check service logs
docker compose logs <service-name>
```

**Stale images:**
```bash
docker compose build --no-cache <service-name>
docker compose up -d <service-name>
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

