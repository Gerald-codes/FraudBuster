
# =============================================
# FILE: scraper.py  (gRPC SERVER — no outbound gRPC)
# =============================================
#!/usr/bin/env python3
"""
Scraper gRPC service (inbound-only).
- Exposes ScraperService.ScrapeAndStore which:
    1) Scrapes Amazon product via your ScraperAPI
    2) Filters reviews whose `date` contains 'Singapore'
    3) **Does NOT call any other gRPC** — it only returns data to the client
       (app_grpc.py is responsible for saving to Mongo via gRPC)

ENV (defaults shown):
  SCRAPER_SERVICE_HOST=0.0.0.0
  SCRAPER_SERVICE_PORT=50053
  SCRAPER_API_KEY=<your_key>   (required; set in .env for docker compose, or the scraper-api secret on k8s)
"""
import os
import re
import time
import requests
import json

from concurrent import futures

import grpc
import scraper_pb2
import scraper_pb2_grpc


def extract_asin_from_url(url: str):
    m = re.search(r"/dp/([A-Za-z0-9]{10})", url)
    return m.group(1) if m else None


SCRAPER_API_KEY = os.getenv("SCRAPER_API_KEY", "")


def scrape_amazon_reviews(url: str):
    asin = extract_asin_from_url(url)
    if not asin:
        raise ValueError("Could not find a product ASIN in the URL (expected .../dp/XXXXXXXXXX)")
    if not SCRAPER_API_KEY:
        raise RuntimeError("SCRAPER_API_KEY is not set")
    payload = {"api_key": SCRAPER_API_KEY, "asin": asin, "country": "sg", "tld": "sg"}
    r = requests.get("https://api.scraperapi.com/structured/amazon/product", params=payload, timeout=90)
    if not r.ok:
        # Don't use raise_for_status(): its message includes the request URL, which contains the API key
        raise RuntimeError(f"ScraperAPI returned HTTP {r.status_code} for ASIN {asin}")
    data = r.json()

    # average_rating = data.get("average_rating", 0)
    # total_reviews = data.get("total_reviews", 0)
    # print(average_rating, total_reviews)

    cleaned = {
        "asin": asin or "",
        "average_rating": data.get("average_rating", 0),
        "total_reviews": data.get("total_reviews", 0),
        "product_name": data.get("name") or "",
        "feature_bullets": data.get("feature_bullets", []) or [],
        "url": url,
        "reviews": [],
    }

    for review in data.get("reviews", []) or []:
        date_field = review.get("date", "")
        if "Singapore" not in date_field:
            continue
        cleaned["reviews"].append({
            "reviewer_name": review.get("username") or "",
            "review_text": review.get("review") or "",
            "date": date_field,
        })
    print(cleaned)

    return cleaned


def strip_read_more(text: str) -> str:
    """Remove a trailing 'Read more' link label if ScraperAPI includes one."""
    text = text.rstrip()
    if text.endswith("Read more"):
        text = text[: -len("Read more")].rstrip()
    return text


class ScraperService(scraper_pb2_grpc.ScraperServiceServicer):
    def ScrapeAndStore(self, request, context):
        """For backward-compat we keep the same RPC name/response fields.
        We no longer store; app_grpc.py will do it. matched/modified/upserted=0 here.
        """
        try:
            cleaned = scrape_amazon_reviews(request.url)
        except ValueError as e:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(e))
        except Exception as e:
            print(f"[grpc][scraper] scrape failed: {e}", flush=True)
            context.abort(grpc.StatusCode.UNAVAILABLE, str(e))
        review_msgs = [
            scraper_pb2.ReviewData(
                asin=cleaned["asin"],
                product_name=cleaned["product_name"],
                reviewer_name=r["reviewer_name"],
                review_text=strip_read_more(r["review_text"]),
                url=cleaned["url"],
            ) for r in cleaned["reviews"]
        ]
        return scraper_pb2.ScrapeResponse(
            success=True,
            error="",
            asin=cleaned["asin"],
            product_name=cleaned["product_name"],
            feature_bullets=cleaned["feature_bullets"],
            average_rating=cleaned["average_rating"],
            total_reviews=cleaned["total_reviews"],
            reviews=review_msgs,
            matched=0,
            modified=0,
            upserted=0,
        )


def serve():
    host = os.getenv("SCRAPER_SERVICE_HOST", "0.0.0.0")
    port = int(os.getenv("SCRAPER_SERVICE_PORT", "50053"))
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    scraper_pb2_grpc.add_ScraperServiceServicer_to_server(ScraperService(), server)
    server.add_insecure_port(f"{host}:{port}")
    server.start()
    print(f"[grpc][scraper] serving on {host}:{port}")
    try:
        while True:
            time.sleep(86400)
    except KeyboardInterrupt:
        server.stop(0)


if __name__ == "__main__":
    serve()








