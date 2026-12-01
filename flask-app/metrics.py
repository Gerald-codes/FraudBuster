# =============================================
# FILE: metrics.py  (Prometheus instrumentation for the API gateway)
# =============================================
"""
Prometheus metrics for the FraudBuster gateway.

Exposed at GET /metrics and scraped by Prometheus. The Grafana dashboard in
observability/grafana is built on these names, so rename them in both places.
"""
import time
from contextlib import contextmanager

from flask import Flask, Response, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

# Buckets cover both paths we care about: ~10ms cache hits and multi-second
# scrape + BERT cold paths.
LATENCY_BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 20, 40, 80)

HTTP_REQUESTS = Counter(
    "fraudbuster_http_requests_total",
    "HTTP requests handled by the gateway",
    ["method", "endpoint", "status"],
)

HTTP_LATENCY = Histogram(
    "fraudbuster_http_request_duration_seconds",
    "HTTP request latency at the gateway",
    ["method", "endpoint"],
    buckets=LATENCY_BUCKETS,
)

ANALYSIS_LATENCY = Histogram(
    "fraudbuster_analysis_duration_seconds",
    "End-to-end product analysis latency, split by where the result came from",
    ["source"],  # cache | database | fresh | error
    buckets=LATENCY_BUCKETS,
)

ANALYSIS_RESULTS = Counter(
    "fraudbuster_analysis_total",
    "Product analyses, split by where the result came from",
    ["source"],
)

GRPC_LATENCY = Histogram(
    "fraudbuster_grpc_call_duration_seconds",
    "Latency of gRPC calls from the gateway to downstream services",
    ["service", "method"],
    buckets=LATENCY_BUCKETS,
)

GRPC_ERRORS = Counter(
    "fraudbuster_grpc_errors_total",
    "Failed gRPC calls from the gateway to downstream services",
    ["service", "method"],
)

# Endpoints we never want to time (they'd drown out real traffic in the graphs)
_SKIP_ENDPOINTS = {"metrics", "health_check", "readiness_check", "healthz", "startup_check", "static"}


@contextmanager
def track_grpc(service: str, method: str):
    """Time a downstream gRPC call and count it as an error if it raises."""
    start = time.perf_counter()
    try:
        yield
    except Exception:
        GRPC_ERRORS.labels(service, method).inc()
        raise
    finally:
        GRPC_LATENCY.labels(service, method).observe(time.perf_counter() - start)


def record_analysis(source: str, started_at: float):
    ANALYSIS_RESULTS.labels(source).inc()
    ANALYSIS_LATENCY.labels(source).observe(time.perf_counter() - started_at)


def init_metrics(app: Flask):
    """Register request timing hooks and the /metrics endpoint."""

    @app.before_request
    def _start_timer():
        request._fb_start = time.perf_counter()

    @app.after_request
    def _record(response):
        endpoint = request.endpoint or "unknown"
        if endpoint not in _SKIP_ENDPOINTS and hasattr(request, "_fb_start"):
            HTTP_LATENCY.labels(request.method, endpoint).observe(time.perf_counter() - request._fb_start)
            HTTP_REQUESTS.labels(request.method, endpoint, str(response.status_code)).inc()
        return response

    @app.route("/metrics")
    def metrics():
        return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)
