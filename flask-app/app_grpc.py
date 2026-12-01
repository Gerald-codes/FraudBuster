# =============================================
# FILE: app_grpc.py  (Flask CLIENT)
# =============================================
from flask import Flask, request
import grpc
import json
import os
import re
from flask import jsonify
import time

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
from redis_helper import get_from_cache, set_in_cache,get_recent_products,get_redis_client
from review_recommendation import calculate_enhanced_recommendation
from metrics import init_metrics, record_analysis, track_grpc

app = Flask(__name__)
init_metrics(app)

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


# ---------------- Core analysis flow (used by the JSON API) ----------------

class AnalysisError(Exception):
    """A user-facing failure, with the HTTP status the JSON API should return."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


def analyze_product(amazon_url: str):
    """
    Analyse an Amazon product URL: Redis cache -> MongoDB -> fresh scrape + scoring.

    Returns (result_dict, source) where source is "cache", "database" or "fresh".
    Raises AnalysisError for anything the user should see.
    """
    started = time.perf_counter()
    amazon_url = (amazon_url or "").strip()

    try:
        cached_result = get_from_cache(amazon_url)
    except Exception as e:
        print(f"[REDIS] Cache read failed: {e}", flush=True)
        cached_result = None
    if cached_result:
        record_analysis("cache", started)
        return json.loads(cached_result), "cache"

    asin = extract_asin_from_url(amazon_url)
    if not asin:
        record_analysis("error", started)
        raise AnalysisError("That doesn't look like an Amazon product link. It should contain /dp/ followed by the product code.")

    print(f"[LOOKUP] Checking database for ASIN: {asin}", flush=True)
    db_result = get_from_database(asin)
    if db_result:
        print(f"[DATABASE] Found existing analysis for ASIN: {asin}", flush=True)
        cache_result(amazon_url, db_result)
        record_analysis("database", started)
        return db_result, "database"

    print("[DATABASE] No existing analysis found, starting scrape...", flush=True)
    try:
        product_name, reviews, feature_bullets, total_reviews, average_rating, asin = get_amazon_reviews(amazon_url)
    except grpc.RpcError as e:
        print(f"[SCRAPER ERROR] {e.code()} - {e.details()}", flush=True)
        record_analysis("error", started)
        raise AnalysisError("We couldn't fetch that product from Amazon. It may no longer be listed, or the scraper is unavailable. Please try again later.", status=502)

    if not reviews:
        record_analysis("error", started)
        raise AnalysisError(f"No Singapore reviews were found for \"{product_name or asin}\", so there's nothing to analyse.", status=404)

    authentic_reviews_score, relevance_score = score_reviews(reviews, feature_bullets)
    recommendation_result = calculate_enhanced_recommendation(authentic_reviews_score, relevance_score, average_rating, len(reviews), total_reviews)

    result = {
        "authentic_reviews_score": authentic_reviews_score,
        "relevance_score": relevance_score,
        "product_name": product_name,
        "reviews": reviews,
        "recommendation": recommendation_result,
        "total_reviews": total_reviews,
        "average_rating": average_rating,
    }

    save_result = save_analysis_to_db(asin, amazon_url, feature_bullets, result)
    if save_result["success"]:
        print(f"[SUCCESS] Saved {save_result['reviews_saved']} reviews to database", flush=True)
    else:
        print(f"[WARNING] Database save failed: {save_result.get('error')}", flush=True)

    cache_result(amazon_url, result)
    record_analysis("fresh", started)
    return result, "fresh"


@app.route("/", methods=["GET"])
def root():
    """The UI lives in the React dashboard; this service is the JSON API."""
    return jsonify({
        "service": "fraudbuster-gateway",
        "endpoints": ["POST /api/analyze", "GET /api/products", "POST /api/classify", "GET /metrics", "GET /health"],
    })


# ---------------- JSON API (used by the React dashboard and the k6 load test) ----------------

@app.route("/api/analyze", methods=["POST"])
def api_analyze():
    body = request.get_json(silent=True) or {}
    url = body.get("url", "")
    if not url:
        return jsonify({"error": "Request body must include a 'url' field."}), 400
    try:
        result, source = analyze_product(url)
    except AnalysisError as e:
        return jsonify({"error": e.message}), e.status
    return jsonify({"source": source, "result": result})


@app.route("/api/products", methods=["GET"])
def api_products():
    """Recently analysed products (from the Redis cache), summarised for the dashboard."""
    products = []
    for p in get_recent_products():
        rec = p.get("recommendation") or {}
        products.append({
            "url": p.get("url"),
            "product_name": p.get("product_name"),
            "authentic_reviews_score": p.get("authentic_reviews_score"),
            "relevance_score": p.get("relevance_score"),
            "average_rating": p.get("average_rating"),
            "total_reviews": p.get("total_reviews"),
            "review_count": len(p.get("reviews") or []),
            "recommendation": rec.get("recommendation"),
            "overall_score": rec.get("overall_score"),
            "risk_level": (rec.get("risk_level") or {}).get("level"),
        })
    products.sort(key=lambda p: (p["product_name"] or "").lower())
    return jsonify({"products": products})


@app.route("/api/classify", methods=["POST"])
def api_classify():
    """Classify a single pasted review with the BERT service."""
    body = request.get_json(silent=True) or {}
    text = (body.get("text") or "").strip()
    if not text:
        return jsonify({"error": "Request body must include a non-empty 'text' field."}), 400
    if len(text) > 5000:
        return jsonify({"error": "Review text must be 5,000 characters or fewer."}), 400
    try:
        with ch_review() as channel, track_grpc("review-classifier", "ClassifyReview"):
            stub = review_classifier_pb2_grpc.ReviewClassifierStub(channel)
            resp = stub.ClassifyReview(review_classifier_pb2.ReviewRequest(review_text=text), timeout=30)
    except grpc.RpcError as e:
        print(f"[CLASSIFIER ERROR] {e.code()} - {e.details()}", flush=True)
        return jsonify({"error": "The review classifier is unavailable. Please try again later."}), 502
    return jsonify({"classification": resp.classification, "confidence": round(resp.confidence, 4)})


def cache_result(amazon_url, result):
    """Best-effort cache write; Redis being down shouldn't break the response."""
    try:
        set_in_cache(amazon_url, result)
    except Exception as e:
        print(f"[REDIS] Cache write failed: {e}", flush=True)

def get_amazon_reviews(url: str):
    """Call ScraperService.ScrapeAndStore (which now only scrapes) and return product_name, reviews, feature_bullets."""
    with ch_scraper() as channel, track_grpc("scraper", "ScrapeAndStore"):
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
                print(f"[CACHE] Data is stale (>8h), re-scraping...")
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
        with ch_review() as channel, track_grpc("review-classifier", "ClassifyReview"):
            stub = review_classifier_pb2_grpc.ReviewClassifierStub(channel)
            resp = stub.ClassifyReview(review_classifier_pb2.ReviewRequest(review_text=review_text))
            return resp.classification
    except grpc.RpcError:
        return 'Unknown'


def calculate_relevance_score(review_text, feature_bullets):
    try:
        with ch_relevance() as channel, track_grpc("relevance-scorer", "CalculateRelevance"):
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


def is_data_stale(last_analyzed_at_str, max_age_minutes=480):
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
        'timestamp': datetime.utcnow().isoformat()
    }), 200


@app.route('/ready')
def readiness_check():
    """
    Kubernetes Readiness Probe
    Checks if the app is ready to receive traffic
    Validates that all critical gRPC services are reachable
    If this fails, Kubernetes will stop sending traffic to this pod
    """
    start_time = time.time()
    
    health_status = {
        'status': 'ready',
        'service': 'flask-app',
        'timestamp': datetime.utcnow().isoformat(),
        'checks': {}
    }
    
    all_healthy = True
    
    # Service configurations to check
    services_to_check = [
        {
            'name': 'review_classifier',
            'host': os.getenv('REVIEW_SERVICE_HOST', 'review-classifier-service'),
            'port': os.getenv('REVIEW_SERVICE_PORT', '50051')
        },
        {
            'name': 'relevance_scorer',
            'host': os.getenv('RELEVANCE_SERVICE_HOST', 'relevance-scorer-service'),
            'port': os.getenv('RELEVANCE_SERVICE_PORT', '50052')
        },
        {
            'name': 'scraper',
            'host': os.getenv('SCRAPER_SERVICE_HOST', 'scraper-service'),
            'port': os.getenv('SCRAPER_SERVICE_PORT', '50053')
        },
        {
            'name': 'mongo_store',
            'host': os.getenv('DATABASE_SERVICE_HOST', 'mongo-store-service'),
            'port': os.getenv('DATABASE_SERVICE_PORT', '50054')
        }
    ]
    
    # Check each gRPC service
    for service in services_to_check:
        try:
            channel = grpc.insecure_channel(
                f"{service['host']}:{service['port']}",
                options=[
                    ('grpc.keepalive_timeout_ms', 5000),
                    ('grpc.keepalive_time_ms', 10000)
                ]
            )
            grpc.channel_ready_future(channel).result(timeout=2)
            channel.close()
            health_status['checks'][service['name']] = 'healthy'
        except grpc.FutureTimeoutError:
            health_status['checks'][service['name']] = 'unhealthy'
            all_healthy = False
        except Exception as e:
            health_status['checks'][service['name']] = 'unhealthy'
            all_healthy = False
    
    # Check Redis (cache - not critical for readiness)
    try:
        redis_client = get_redis_client()  # Use your existing function
        redis_client.ping()
        health_status['checks']['redis'] = 'healthy'
    except Exception as e:
        health_status['checks']['redis'] = 'unhealthy'
        # Redis is cache, not critical - don't fail readiness for Redis
        # all_healthy = False  # Uncomment if Redis is critical
    
    # Calculate response time
    response_time_ms = round((time.time() - start_time) * 1000, 2)
    health_status['response_time_ms'] = response_time_ms
    
    # Return status
    if all_healthy:
        health_status['status'] = 'ready'
        return jsonify(health_status), 200
    else:
        health_status['status'] = 'not_ready'
        return jsonify(health_status), 503


@app.route('/healthz')
def healthz():
    """
    Detailed health status - for monitoring dashboards and debugging
    Used by: Prometheus, Grafana, monitoring tools
    Returns: Comprehensive service health + latency metrics
    """
    start_time = time.time()
    
    health_data = {
        'status': 'healthy',
        'service': 'flask-app',
        'version': '1.0.0',  # Update with your version
        'timestamp': datetime.utcnow().isoformat(),
        'summary': {},
        'services': {}
    }
    
    # Service configurations to check with detailed info
    services_to_check = [
        {
            'name': 'review_classifier',
            'host': os.getenv('REVIEW_SERVICE_HOST', 'review-classifier-service'),
            'port': os.getenv('REVIEW_SERVICE_PORT', '50051'),
            'type': 'grpc'
        },
        {
            'name': 'relevance_scorer',
            'host': os.getenv('RELEVANCE_SERVICE_HOST', 'relevance-scorer-service'),
            'port': os.getenv('RELEVANCE_SERVICE_PORT', '50052'),
            'type': 'grpc'
        },
        {
            'name': 'scraper',
            'host': os.getenv('SCRAPER_SERVICE_HOST', 'scraper-service'),
            'port': os.getenv('SCRAPER_SERVICE_PORT', '50053'),
            'type': 'grpc'
        },
        {
            'name': 'mongo_store',
            'host': os.getenv('DATABASE_SERVICE_HOST', 'mongo-store-service'),
            'port': os.getenv('DATABASE_SERVICE_PORT', '50054'),
            'type': 'grpc'
        }
    ]
    
    # Check each gRPC service with latency
    for service in services_to_check:
        svc_start = time.time()
        try:
            channel = grpc.insecure_channel(
                f"{service['host']}:{service['port']}",
                options=[
                    ('grpc.keepalive_timeout_ms', 5000),
                    ('grpc.keepalive_time_ms', 10000)
                ]
            )
            grpc.channel_ready_future(channel).result(timeout=2)
            channel.close()
            latency_ms = round((time.time() - svc_start) * 1000, 2)
            
            health_data['services'][service['name']] = {
                'status': 'up',
                'type': service['type'],
                'endpoint': f"{service['host']}:{service['port']}",
                'latency_ms': latency_ms
            }
        except grpc.FutureTimeoutError:
            health_data['services'][service['name']] = {
                'status': 'timeout',
                'type': service['type'],
                'endpoint': f"{service['host']}:{service['port']}",
                'error': 'Connection timeout (2s)'
            }
            health_data['status'] = 'degraded'
        except Exception as e:
            health_data['services'][service['name']] = {
                'status': 'down',
                'type': service['type'],
                'endpoint': f"{service['host']}:{service['port']}",
                'error': str(e)[:100]
            }
            health_data['status'] = 'degraded'
    
    # Check Redis with latency
    redis_start = time.time()
    try:
        redis_client = get_redis_client()  # Use your existing function
        redis_client.ping()
        redis_latency = round((time.time() - redis_start) * 1000, 2)
        
        # Get Redis connection info
        redis_host = os.getenv('REDIS_HOST', 'redis-service')
        redis_port = os.getenv('REDIS_PORT', '6379')
        
        health_data['services']['redis'] = {
            'status': 'up',
            'type': 'cache',
            'endpoint': f"{redis_host}:{redis_port}",
            'latency_ms': redis_latency
        }
    except Exception as e:
        redis_host = os.getenv('REDIS_HOST', 'redis-service')
        redis_port = os.getenv('REDIS_PORT', '6379')
        
        health_data['services']['redis'] = {
            'status': 'down',
            'type': 'cache',
            'endpoint': f"{redis_host}:{redis_port}",
            'error': str(e)[:100]
        }
        # Redis down doesn't make overall status unhealthy (it's cache)
    
    # Calculate summary
    total_services = len(health_data['services'])
    healthy_services = sum(1 for s in health_data['services'].values() if s['status'] == 'up')
    
    health_data['summary'] = {
        'total_services': total_services,
        'healthy': healthy_services,
        'unhealthy': total_services - healthy_services,
        'health_percentage': round((healthy_services / total_services * 100), 1) if total_services > 0 else 0
    }
    
    # Update overall status based on critical services
    critical_services = ['review_classifier', 'relevance_scorer', 'scraper', 'mongo_store']
    critical_healthy = sum(
        1 for name in critical_services 
        if health_data['services'].get(name, {}).get('status') == 'up'
    )
    
    if critical_healthy == len(critical_services):
        health_data['status'] = 'healthy'
    elif critical_healthy > 0:
        health_data['status'] = 'degraded'
    else:
        health_data['status'] = 'unhealthy'
    
    # Total response time
    total_response_time = round((time.time() - start_time) * 1000, 2)
    health_data['response_time_ms'] = total_response_time
    
    return jsonify(health_data), 200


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
    app.run(host='0.0.0.0', port=5000, debug=os.getenv('FLASK_DEBUG') == '1')


