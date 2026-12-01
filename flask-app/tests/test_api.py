import grpc
import pytest

URL = "https://www.amazon.sg/Some-Headphones/dp/B0BS1QCFHX/"

REVIEWS = [
    {"asin": "B0BS1QCFHX", "product_name": "Headphones", "reviewer_name": "A",
     "review_text": "Great noise cancelling, battery lasts all week.", "url": URL},
    {"asin": "B0BS1QCFHX", "product_name": "Headphones", "reviewer_name": "B",
     "review_text": "Amazing product highly recommend five stars.", "url": URL},
]


@pytest.fixture
def scraped(gateway, monkeypatch):
    monkeypatch.setattr(gateway, "get_amazon_reviews",
                        lambda url: ("Headphones", [dict(r) for r in REVIEWS], ["Noise cancelling", "Battery"], 120, 4.5, "B0BS1QCFHX"))
    labels = iter(["Original", "Machine-generated"])
    monkeypatch.setattr(gateway, "classify_fake_review", lambda text: next(labels))
    monkeypatch.setattr(gateway, "calculate_relevance_score", lambda text, bullets: 0.5)
    return gateway


def test_analyze_fresh_then_cached(scraped):
    client = scraped.app.test_client()

    first = client.post("/api/analyze", json={"url": URL})
    assert first.status_code == 200
    body = first.get_json()
    assert body["source"] == "fresh"
    assert body["result"]["product_name"] == "Headphones"
    assert body["result"]["authentic_reviews_score"] == 50.0
    assert body["result"]["relevance_score"] == 50.0

    second = client.post("/api/analyze", json={"url": URL})
    assert second.get_json()["source"] == "cache"


def test_analyze_requires_url(gateway):
    resp = gateway.app.test_client().post("/api/analyze", json={})
    assert resp.status_code == 400


def test_analyze_rejects_non_amazon_link(gateway):
    resp = gateway.app.test_client().post("/api/analyze", json={"url": "https://example.com/item"})
    assert resp.status_code == 400
    assert "/dp/" in resp.get_json()["error"]


def test_analyze_scraper_failure_returns_502(gateway, monkeypatch):
    class FakeRpcError(grpc.RpcError):
        def code(self): return grpc.StatusCode.UNAVAILABLE
        def details(self): return "down"

    def boom(url):
        raise FakeRpcError()

    monkeypatch.setattr(gateway, "get_amazon_reviews", boom)
    resp = gateway.app.test_client().post("/api/analyze", json={"url": URL})
    assert resp.status_code == 502


def test_products_lists_cached_analyses(scraped):
    client = scraped.app.test_client()
    client.post("/api/analyze", json={"url": URL})
    products = client.get("/api/products").get_json()["products"]
    assert len(products) == 1
    assert products[0]["product_name"] == "Headphones"
    assert products[0]["review_count"] == 2


def test_classify_validates_input(gateway):
    client = gateway.app.test_client()
    assert client.post("/api/classify", json={"text": "  "}).status_code == 400
    assert client.post("/api/classify", json={"text": "x" * 5001}).status_code == 400


def test_root_describes_the_api(gateway):
    body = gateway.app.test_client().get("/").get_json()
    assert "POST /api/analyze" in body["endpoints"]


def test_metrics_endpoint_reports_analysis_sources(scraped):
    client = scraped.app.test_client()
    client.post("/api/analyze", json={"url": URL})
    client.post("/api/analyze", json={"url": URL})
    text = client.get("/metrics").get_data(as_text=True)
    assert 'fraudbuster_analysis_total{source="fresh"}' in text
    assert 'fraudbuster_analysis_total{source="cache"}' in text
    assert "fraudbuster_http_request_duration_seconds_bucket" in text
