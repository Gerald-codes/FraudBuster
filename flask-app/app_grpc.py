# =============================================
# FILE: app_grpc.py  (Flask CLIENT)
# =============================================
from flask import Flask, render_template, request
import grpc
import json
import os

# --- protos
import review_classifier_pb2
import review_classifier_pb2_grpc
import scraper_pb2
import scraper_pb2_grpc
import mongo_store_pb2
import mongo_store_pb2_grpc
import relevance_scorer_pb2
import relevance_scorer_pb2_grpc

from redis_helper import get_from_cache, set_in_cache
from review_recommendation import calculate_enhanced_recommendation
app = Flask(__name__)

# ---------------- gRPC endpoints (all connections centralized here) ----------------
REVIEW_SERVICE_HOST = os.getenv('REVIEW_SERVICE_HOST', 'localhost')
REVIEW_SERVICE_PORT = os.getenv('REVIEW_SERVICE_PORT', '50051')
SCRAPER_SERVICE_HOST = os.getenv('SCRAPER_SERVICE_HOST', 'localhost')
SCRAPER_SERVICE_PORT = os.getenv('SCRAPER_SERVICE_PORT', '50053')
RELEVANCE_SERVICE_HOST = os.getenv('RELEVANCE_SERVICE_HOST', 'localhost')
RELEVANCE_SERVICE_PORT = os.getenv('RELEVANCE_SERVICE_PORT', '50052')
DB_SERVICE_HOST = os.getenv('DATABASE_SERVICE_HOST', 'localhost')
DB_SERVICE_PORT = os.getenv('DATABASE_SERVICE_PORT', '50054')


def ch_review():
    return grpc.insecure_channel(f'{REVIEW_SERVICE_HOST}:{REVIEW_SERVICE_PORT}')

def ch_scraper():
    return grpc.insecure_channel(f'{SCRAPER_SERVICE_HOST}:{SCRAPER_SERVICE_PORT}')

def ch_relevance():
    return grpc.insecure_channel(f'{RELEVANCE_SERVICE_HOST}:{RELEVANCE_SERVICE_PORT}')

def ch_db():
    return grpc.insecure_channel(f'{DB_SERVICE_HOST}:{DB_SERVICE_PORT}')

# -----------------------------------------------------------------------------------

@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        amazon_url = request.form["amazon_url"]

        cached_result = get_from_cache(amazon_url)
        if cached_result:
            result = json.loads(cached_result)
            print(f"cache result found! {result}")
            return render_template("index.html", result=result)

        print("no result found in cache")
        # (1) Scrape via scraper gRPC — inbound-only service
        product_name, reviews, feature_bullets,total_reviews,average_rating = get_amazon_reviews(amazon_url)

        # (2) Persist via mongo_store gRPC
        push_result = push_reviews_to_db(reviews, product_name, amazon_url)
        # push_result contains counts; not strictly needed for UI

        # (3) Score
        authentic_reviews_score, relevance_score = score_reviews(reviews, feature_bullets)
        recommendation_result = calculate_enhanced_recommendation(authentic_reviews_score,relevance_score,average_rating,len(reviews),total_reviews)

        result = {
            "authentic_reviews_score": authentic_reviews_score,
            "relevance_score": relevance_score,
            "product_name": product_name,
            "reviews": reviews,
            "recommendation": recommendation_result,  # Add this
            "total_reviews": total_reviews,           # Add this
            "average_rating": average_rating         # Add this
        }
        # Only cache if there are reviews
        if reviews and len(reviews) > 0:
            set_in_cache(amazon_url, result, ttl=3600)
        #suppose to check local DB if cannot find review in caches
        return render_template("index.html", result=result)

    return render_template("index.html", result=None)

def get_amazon_reviews(url: str):
    """Call ScraperService.ScrapeAndStore (which now only scrapes) and return product_name, reviews, feature_bullets."""
    with ch_scraper() as channel:
        stub = scraper_pb2_grpc.ScraperServiceStub(channel)
        resp = stub.ScrapeAndStore(scraper_pb2.ScrapeRequest(url=url))
        # Map to plain dicts for local processing
        reviews = [{
            "asin": r.asin,
            "product_name": r.product_name,
            "reviewer_name": r.reviewer_name,
            "review_text": r.review_text,
            "url": r.url,
        } for r in resp.reviews]
        return resp.product_name, reviews, list(resp.feature_bullets),resp.total_reviews,resp.average_rating


def push_reviews_to_db(reviews, product_name: str, url: str):
    """Send reviews to mongo_store over gRPC from the client layer (centralized here)."""
    # Convert to the DB service's ReviewData messages
    # Expecting fields: asin, product_name, reviewer_name, review_text, url
    with ch_db() as channel:
        stub = mongo_store_pb2_grpc.ReviewDatabaseStub(channel)
        msgs = []
        for r in reviews:
            msgs.append(mongo_store_pb2.ReviewData(
                asin=r.get("asin", ""),
                product_name=product_name or r.get("product_name", ""),
                reviewer_name=r.get("reviewer_name", ""),
                review_text=r.get("review_text", ""),
                url=url,
            ))
        if not msgs:
            return {"success": True, "matched": 0, "modified": 0, "upserted": 0, "error": "nothing to write"}
        resp = stub.SaveReviews(mongo_store_pb2.SaveReviewsRequest(reviews=msgs))
        return {"success": resp.success, "matched": resp.matched, "modified": resp.modified, "upserted": resp.upserted, "error": resp.error}


def classify_fake_review(review_text: str) -> str:
    try:
        with ch_review() as channel:
            stub = review_classifier_pb2_grpc.ReviewClassifierStub(channel)
            resp = stub.ClassifyReview(review_classifier_pb2.ReviewRequest(review_text=review_text))
            return resp.classification
    except grpc.RpcError:
        return 'Unknown'


def calculate_relevance_score(review_text, feature_bullets):
    try:
        with ch_relevance() as channel:
            stub = relevance_scorer_pb2_grpc.RelevanceScorerStub(channel)
            resp = stub.CalculateRelevance(relevance_scorer_pb2.RelevanceRequest(review_text=review_text, feature_bullets=feature_bullets))
            return resp.relevance_score
    except grpc.RpcError:
        return 0.0


def score_reviews(reviews, feature_bullets):
    total_relevance_score = 0
    original_reviews = 0
    total_reviews = len(reviews)

    for review in reviews:
        review_text = review['review_text']
        review['classification'] = classify_fake_review(review_text)
        if review['classification'] == 'Original':
            original_reviews += 1
        relevance_score = calculate_relevance_score(review_text, feature_bullets) * 100
        review['relevance_score'] = round(relevance_score, 2)
        total_relevance_score += relevance_score

    authentic_reviews_score = (original_reviews / total_reviews) * 100 if total_reviews > 0 else 0
    average_relevance_score = total_relevance_score / total_reviews if total_reviews > 0 else 0
    return round(authentic_reviews_score, 2), round(average_relevance_score, 2)


if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5000, debug=True)



