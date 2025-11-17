# =============================================
# FILE: app_grpc.py  (Flask CLIENT)
# =============================================
from flask import Flask, render_template, request
import grpc
import json
import os
import re
from flask import jsonify

# --- protos
import review_classifier_pb2
import review_classifier_pb2_grpc
import scraper_pb2
import scraper_pb2_grpc
import mongo_store_pb2
import mongo_store_pb2_grpc
import relevance_scorer_pb2
import relevance_scorer_pb2_grpc
from datetime import datetime, timedelta
from redis_helper import get_from_cache, set_in_cache,get_recent_products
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
    top_products = get_recent_products()
    if request.method == "POST":
        amazon_url = request.form["amazon_url"]

        cached_result = get_from_cache(amazon_url)
        if cached_result:
            result = json.loads(cached_result)
            print(f"cache result found! {result}")
            return render_template("index.html", result=result)

        print("no result found in cache")
        asin = extract_asin_from_url(amazon_url)
        print(f"[LOOKUP] Checking database for ASIN: {asin}", flush=True)
        
        # Step 3: Check database
        db_result = get_from_database(asin)
        if db_result:
            print(f"[DATABASE] Found existing analysis for ASIN: {asin}", flush=True)
            # Cache the database result for faster future lookups
            return render_template("index.html", result=db_result)
        

        
        print(f"[DATABASE] No existing analysis found, starting scrape...", flush=True)
        
        # (1) Scrape via scraper gRPC — inbound-only service
        product_name, reviews, feature_bullets,total_reviews,average_rating,asin = get_amazon_reviews(amazon_url)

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
        # After building result dict
        print(f"[DEBUG] Total reviews in result: {len(result['reviews'])}", flush=True)
        print(f"[DEBUG] Sample review: {result['reviews'][0] if result['reviews'] else 'NONE'}", flush=True)
        print(f"[DEBUG] ASIN: {asin}", flush=True)
        db_result = save_analysis_to_db(asin,amazon_url, feature_bullets, result)
        if db_result["success"]:
            print(f"[SUCCESS] Saved {db_result['reviews_saved']} reviews to database")
        else:
            print(f"[WARNING] Database save failed: {db_result.get('error')}")
        return render_template("index.html", result=result)

    return render_template("index.html", result=None,top_products=top_products)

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
        return resp.product_name, reviews, list(resp.feature_bullets),resp.total_reviews,resp.average_rating,resp.asin

def get_from_database(asin):
    """
    Retrieve product analysis from database by ASIN.
    Returns result dict if found, None if not found.
    """
    if not asin:
        print("[DATABASE] No ASIN provided", flush=True)
        return None
    
    try:
        with ch_db() as channel:
            stub = mongo_store_pb2_grpc.ReviewDatabaseStub(channel)
            
            # Get product from database
            product_resp = stub.GetProduct(
                mongo_store_pb2.GetProductRequest(asin=asin)
            )
            
            if not product_resp.found:
                print(f"[DATABASE] Product {asin} not found", flush=True)
                return None
            
            # Get reviews for this product
            reviews_resp = stub.GetReviews(
                mongo_store_pb2.GetReviewsRequest(asin=asin, limit=100)
            )
            
            print(f"[DATABASE] Found product and {reviews_resp.total_count} reviews", flush=True)
            
            # Convert protobuf to result dict format
            p = product_resp.product
            rec = p.recommendation
            if is_data_stale(p.last_analyzed_at):
                print(f"[CACHE] Data is stale (>5min), re-scraping...")
                return False
            
            result = {
                "authentic_reviews_score": p.authentic_percentage,
                "relevance_score": p.average_relevance_score,
                "product_name": p.product_name,
                "reviews": [
                    {
                        "reviewer_name": r.reviewer_name,
                        "review_text": r.review_text,
                        "classification": r.authenticity,
                        "relevance_score": r.relevance_score * 100  # Convert back to percentage
                    }
                    for r in reviews_resp.reviews
                ],
                "recommendation": {
                    "score": rec.score,
                    "action": rec.action,
                    "recommendation": rec.recommendation,
                    "risk_level": {
                        "level": rec.risk_level.level,
                        "icon": rec.risk_level.icon
                    },
                    "emoji": rec.emoji,
                    "color": rec.color,
                    "message": rec.message,
                    "overall_score": rec.overall_score,
                    "confidence": rec.confidence,
                    "volume_credibility": rec.volume_credibility,
                    "insights": list(rec.insights),
                    "adjustments": list(rec.adjustments),
                    "breakdown": {
                        "authenticity": rec.breakdown.authenticity,
                        "relevance": rec.breakdown.relevance,
                        "rating": rec.breakdown.rating,
                        "volume": rec.breakdown.volume,
                        "max_points": {
                            "authenticity": rec.breakdown.max_points.authenticity,
                            "relevance": rec.breakdown.max_points.relevance,
                            "rating": rec.breakdown.max_points.rating,
                            "volume": rec.breakdown.max_points.volume
                        },
                        "weights": {
                            "authenticity": rec.breakdown.weights.authenticity,
                            "relevance": rec.breakdown.weights.relevance,
                            "rating": rec.breakdown.weights.rating,
                            "volume": rec.breakdown.weights.volume
                        },
                        "authenticity_contribution": rec.breakdown.authenticity_contribution,
                        "relevance_contribution": rec.breakdown.relevance_contribution,
                        "rating_contribution": rec.breakdown.rating_contribution,
                        "volume_boost": rec.breakdown.volume_boost,
                        "confidence_multiplier": rec.breakdown.confidence_multiplier
                    }
                },
                "total_reviews": p.amazon_total_reviews,
                "average_rating": p.amazon_rating
            }
            
            return result
            
    except grpc.RpcError as e:
        print(f"[DATABASE ERROR] gRPC error: {e.code()} - {e.details()}", flush=True)
        return None
    except Exception as e:
        print(f"[DATABASE ERROR] {str(e)}", flush=True)
        import traceback
        traceback.print_exc()
        return None
    
def save_analysis_to_db(asin, amazon_url, feature_bullets, result):
    """
    Save analysis results to MongoDB via gRPC.
    
    Args:
        asin: Product ASIN
        amazon_url: Product URL
        feature_bullets: List of product features
        result: The result dict containing all analysis data
    
    Returns:
        dict: Response with success status
    """
    try:
        with ch_db() as channel:
            stub = mongo_store_pb2_grpc.ReviewDatabaseStub(channel)
            
            # 1. Save individual reviews
            review_messages = []
            for review in result["reviews"]:
                review_messages.append(mongo_store_pb2.ReviewData(
                    asin=asin,
                    product_name=result["product_name"],
                    reviewer_name=review["reviewer_name"],
                    review_text=review["review_text"],
                    url=amazon_url,
                    authenticity=review["classification"],
                    relevance_score=review["relevance_score"] / 100  # Convert to 0-1
                ))
            
            reviews_resp = stub.SaveReviews(
                mongo_store_pb2.SaveReviewsRequest(reviews=review_messages)
            )
            print(f"[DB] Saved reviews: {reviews_resp.upserted} new, {reviews_resp.modified} updated")
            
         # 2. Save product analysis
            rec = result["recommendation"]
            bd = rec["breakdown"]
            # Build nested protobuf messages
            max_points = mongo_store_pb2.RecommendationBreakdown.MaxPoints(
                **bd["max_points"]
            )
            
            weights = mongo_store_pb2.RecommendationBreakdown.Weights(
                **bd["weights"]
            )
            
            breakdown = mongo_store_pb2.RecommendationBreakdown(
                authenticity=bd["authenticity"],
                relevance=bd["relevance"],
                rating=bd["rating"],
                volume=bd["volume"],
                max_points=max_points,
                weights=weights,
                authenticity_contribution=bd["authenticity_contribution"],
                relevance_contribution=bd["relevance_contribution"],
                rating_contribution=bd["rating_contribution"],
                volume_boost=bd["volume_boost"],
                confidence_multiplier=bd["confidence_multiplier"]
            )
            
            risk_level = mongo_store_pb2.RiskLevel(
                level=rec["risk_level"]["level"],
                icon=rec["risk_level"]["icon"]
            )
            
            recommendation = mongo_store_pb2.RecommendationResult(
                score=rec["score"],
                action=rec["action"],
                recommendation=rec["recommendation"],
                risk_level=risk_level,
                emoji=rec["emoji"],
                color=rec["color"],
                message=rec["message"],
                overall_score=rec["overall_score"],
                confidence=rec["confidence"],
                volume_credibility=rec["volume_credibility"],
                insights=rec["insights"],
                adjustments=rec["adjustments"],
                breakdown=breakdown
            )
            
            product_msg = mongo_store_pb2.ProductAnalysis(
                asin=asin,
                product_name=result["product_name"],
                url=amazon_url,
                amazon_rating=result["average_rating"],
                amazon_total_reviews=result["total_reviews"],
                feature_bullets=feature_bullets,
                reviews_analyzed=len(result["reviews"]),
                authentic_percentage=result["authentic_reviews_score"],
                average_relevance_score=result["relevance_score"],
                recommendation=recommendation
            )
            
            product_resp = stub.SaveProductAnalysis(
                mongo_store_pb2.SaveProductAnalysisRequest(product=product_msg)
            )
            print(f"[DB] Saved product: new={product_resp.is_new}, success={product_resp.success}")
            
            return {
                "success": True,
                "reviews_saved": reviews_resp.upserted + reviews_resp.modified,
                "product_is_new": product_resp.is_new
            }
            
    except grpc.RpcError as e:
        print(f"[DB ERROR] gRPC error: {e.code()} - {e.details()}")
        return {
            "success": False,
            "error": f"Database error: {e.details()}"
        }
    except Exception as e:
        print(f"[DB ERROR] Unexpected error: {str(e)}")
        return {
            "success": False,
            "error": f"Unexpected error: {str(e)}"
        }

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

def extract_asin_from_url(url: str):
    m = re.search(r"/dp/([A-Za-z0-9]{10})", url)
    return m.group(1) if m else None


def is_data_stale(last_analyzed_at_str, max_age_minutes=800):
    """Check if data is older than specified minutes"""
    if not last_analyzed_at_str:
        return True  # No timestamp = stale
    
    try:
        # Parse ISO format timestamp
        last_analyzed = datetime.fromisoformat(last_analyzed_at_str.replace('Z', '+00:00'))
        now = datetime.utcnow()
        age = now - last_analyzed
        
        is_stale = age > timedelta(minutes=max_age_minutes)
        print(f"[STALE CHECK] Last analyzed: {last_analyzed_at_str}, Age: {age}, Stale: {is_stale}", flush=True)
        return is_stale
    except Exception as e:
        print(f"[STALE CHECK] Error parsing date: {e}", flush=True)
        return True  # If error, consider it stale

@app.route('/health')
def health_check():
    """
    Kubernetes Liveness Probe
    Checks if the Flask application itself is alive and responding
    If this fails, Kubernetes will restart the pod
    
    This should be SIMPLE - only check if Flask is running
    Don't check dependencies here (that's what /ready is for)
    """
    return jsonify({
        'status': 'healthy',
        'service': 'flask-app',
        'timestamp': datetime.now().isoformat()
    }), 200


@app.route('/ready')
def readiness_check():
    """
    Kubernetes Readiness Probe
    Checks if the app is ready to receive traffic
    Validates that all critical gRPC services are reachable
    If this fails, Kubernetes will stop sending traffic to this pod
    """
    
    health_status = {
        'status': 'ready',
        'service': 'flask-app',
        'timestamp': datetime.now().isoformat(),
        'checks': {}
    }
    
    all_healthy = True
    
    # Check Review Classifier service
    try:
        review_channel = grpc.insecure_channel(
            f"{os.getenv('REVIEW_SERVICE_HOST', 'review-classifier')}:{os.getenv('REVIEW_SERVICE_PORT', '50051')}",
            options=[('grpc.keepalive_timeout_ms', 5000)]
        )
        # Try to connect with 2 second timeout
        grpc.channel_ready_future(review_channel).result(timeout=2)
        review_channel.close()
        health_status['checks']['review_classifier'] = 'healthy'
    except Exception as e:
        health_status['checks']['review_classifier'] = f'unhealthy: {str(e)}'
        all_healthy = False
    
    # Check Relevance Scorer service
    try:
        relevance_channel = grpc.insecure_channel(
            f"{os.getenv('RELEVANCE_SERVICE_HOST', 'relevance-scorer')}:{os.getenv('RELEVANCE_SERVICE_PORT', '50052')}",
            options=[('grpc.keepalive_timeout_ms', 5000)]
        )
        grpc.channel_ready_future(relevance_channel).result(timeout=2)
        relevance_channel.close()
        health_status['checks']['relevance_scorer'] = 'healthy'
    except Exception as e:
        health_status['checks']['relevance_scorer'] = f'unhealthy: {str(e)}'
        all_healthy = False
    
    # Check Scraper service
    try:
        scraper_channel = grpc.insecure_channel(
            f"{os.getenv('SCRAPER_SERVICE_HOST', 'scraper')}:{os.getenv('SCRAPER_SERVICE_PORT', '50053')}",
            options=[('grpc.keepalive_timeout_ms', 5000)]
        )
        grpc.channel_ready_future(scraper_channel).result(timeout=2)
        scraper_channel.close()
        health_status['checks']['scraper'] = 'healthy'
    except Exception as e:
        health_status['checks']['scraper'] = f'unhealthy: {str(e)}'
        all_healthy = False
    
    # Check Mongo Store service
    try:
        database_channel = grpc.insecure_channel(
            f"{os.getenv('DATABASE_SERVICE_HOST', 'mongo-store')}:{os.getenv('DATABASE_SERVICE_PORT', '50054')}",
            options=[('grpc.keepalive_timeout_ms', 5000)]
        )
        grpc.channel_ready_future(database_channel).result(timeout=2)
        database_channel.close()
        health_status['checks']['mongo_store'] = 'healthy'
    except Exception as e:
        health_status['checks']['mongo_store'] = f'unhealthy: {str(e)}'
        all_healthy = False
    
    # Check Redis (optional - comment out if you want)
    try:
        import redis
        redis_client = redis.Redis(
            host=os.getenv('REDIS_HOST', 'redis'),
            port=int(os.getenv('REDIS_PORT', 6379)),
            socket_connect_timeout=2,
            socket_timeout=2
        )
        redis_client.ping()
        health_status['checks']['redis'] = 'healthy'
    except Exception as e:
        health_status['checks']['redis'] = f'unhealthy: {str(e)}'
        # Redis is cache, not critical - don't fail readiness for Redis
        # all_healthy = False  # Uncomment if Redis is critical
    
    # Return status
    if all_healthy:
        health_status['status'] = 'ready'
        return jsonify(health_status), 200
    else:
        health_status['status'] = 'not ready'
        return jsonify(health_status), 503


@app.route('/healthz')
def healthz():
    """
    Alternative health endpoint (some K8s setups prefer /healthz)
    Same as /health
    """
    return health_check()


# Optional: Startup probe (for slow-starting applications)
@app.route('/startup')
def startup_check():
    """
    Kubernetes Startup Probe
    Checks if the application has finished starting up
    This runs before liveness and readiness probes
    """
    # For Flask, if we can respond, we're started
    return jsonify({
        'status': 'started',
        'service': 'flask-app'
    }), 200


if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5000, debug=True)


