#!/usr/bin/env python3
"""
Scheduled job to refresh product data daily via gRPC.
Reuses Flask app functions.
"""
import time
import schedule
from datetime import datetime
import os
import grpc
import re

# Import gRPC protos
import review_classifier_pb2
import review_classifier_pb2_grpc
import scraper_pb2
import scraper_pb2_grpc
import mongo_store_pb2
import mongo_store_pb2_grpc
import relevance_scorer_pb2
import relevance_scorer_pb2_grpc

# Import from your utils
from redis_helper import set_in_cache, get_from_cache
from review_recommendation import calculate_enhanced_recommendation

# URLs to refresh daily
MONITORED_URLS = [
    "https://www.amazon.sg//LENCENT-International-Retractable-Universal-Worldwide/dp/B0DKHP2YXJ/ref=zg_bs_g_electronics_d_sccl_6/356-5061567-8309331?psc=1",
    "https://www.amazon.sg/UGREEN-Charging-Compatible-Matebook-Chromebook/dp/B08D6NCQ1Z/ref=zg_bs_g_electronics_d_sccl_2/356-5061567-8309331?th=1",
    "https://www.amazon.sg/LENCENT-Extension-Outlets-Braided-Office/dp/B08LPD7ZGT/ref=zg_bs_g_electronics_d_sccl_3/356-5061567-8309331?th=1",
    "https://www.amazon.sg/UGREEN-Ethernet-2000MHz-Compatible-Extender/dp/B0875NB89J/ref=zg_bs_g_electronics_d_sccl_4/356-5061567-8309331?th=1",
    "https://www.amazon.sg/UGREEN-Braided-Charging-Compatible-iPhone/dp/B07PP2QHZD/ref=zg_bs_g_electronics_d_sccl_5/356-5061567-8309331?th=1",
]

# ============ COPY gRPC channel functions from Flask ============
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

# ============ COPY utility functions from Flask ============

def extract_asin_from_url(url: str):
    m = re.search(r"/dp/([A-Za-z0-9]{10})", url)
    return m.group(1) if m else None
def wait_for_service(service_name, channel_func, timeout=300):
    """Wait for gRPC service to be ready"""
    print(f"[SCHEDULER] Waiting for {service_name} to be ready...", flush=True)
    
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            with channel_func() as channel:
                # Try to make a test call
                if service_name == "BERT":
                    stub = review_classifier_pb2_grpc.ReviewClassifierStub(channel)
                    stub.ClassifyReview(
                        review_classifier_pb2.ReviewRequest(review_text="test"),
                        timeout=5
                    )
                elif service_name == "Relevance":
                    stub = relevance_scorer_pb2_grpc.RelevanceScorerStub(channel)
                    stub.CalculateRelevance(
                        relevance_scorer_pb2.RelevanceRequest(
                            review_text="test",
                            feature_bullets=["test"]
                        ),
                        timeout=5
                    )
                elif service_name == "Scraper":
                    stub = scraper_pb2_grpc.ScraperServiceStub(channel)
                    # Just connect, don't scrape
                    grpc.channel_ready_future(channel).result(timeout=5)
                elif service_name == "Database":
                    stub = mongo_store_pb2_grpc.ReviewDatabaseStub(channel)
                    grpc.channel_ready_future(channel).result(timeout=5)
                
                print(f"[SCHEDULER] ✓ {service_name} is ready!", flush=True)
                return True
                
        except grpc.RpcError as e:
            if e.code() == grpc.StatusCode.UNAVAILABLE:
                print(f"[SCHEDULER] {service_name} not ready yet, waiting...", flush=True)
                time.sleep(5)
            else:
                print(f"[SCHEDULER] {service_name} error: {e.code()}, retrying...", flush=True)
                time.sleep(5)
        except Exception as e:
            print(f"[SCHEDULER] {service_name} connection error: {e}, retrying...", flush=True)
            time.sleep(5)
    
    print(f"[SCHEDULER] ⚠️ Timeout waiting for {service_name}", flush=True)
    return False

def wait_for_all_services():
    """Wait for all gRPC services to be ready"""
    print("=" * 70, flush=True)
    print("[SCHEDULER] Checking service readiness...", flush=True)
    print("=" * 70, flush=True)
    
    services = [
        ("BERT", ch_review),
        ("Relevance", ch_relevance),
        ("Scraper", ch_scraper),
        ("Database", ch_db)
    ]
    
    for service_name, channel_func in services:
        if not wait_for_service(service_name, channel_func):
            print(f"[SCHEDULER] ⚠️ {service_name} not available, proceeding anyway...", flush=True)
    
    print("=" * 70, flush=True)
    print("[SCHEDULER] All services ready!", flush=True)
    print("=" * 70, flush=True)
def get_amazon_reviews(url: str):
    """Call ScraperService.ScrapeAndStore - same as Flask"""
    with ch_scraper() as channel:
        stub = scraper_pb2_grpc.ScraperServiceStub(channel)
        resp = stub.ScrapeAndStore(scraper_pb2.ScrapeRequest(url=url))
        reviews = [{
            "asin": r.asin,
            "product_name": r.product_name,
            "reviewer_name": r.reviewer_name,
            "review_text": r.review_text,
            "url": r.url,
        } for r in resp.reviews]
        return resp.product_name, reviews, list(resp.feature_bullets), resp.total_reviews, resp.average_rating, resp.asin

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
            resp = stub.CalculateRelevance(
                relevance_scorer_pb2.RelevanceRequest(
                    review_text=review_text, 
                    feature_bullets=feature_bullets
                )
            )
            return resp.relevance_score
    except grpc.RpcError:
        return 0.0

def score_reviews(reviews, feature_bullets):
    """Same as Flask - scores all reviews"""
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

def save_analysis_to_db(asin, amazon_url, feature_bullets, result):
    """Same as Flask - saves to MongoDB"""
    try:
        with ch_db() as channel:
            stub = mongo_store_pb2_grpc.ReviewDatabaseStub(channel)
            
            # Save reviews
            review_messages = []
            for review in result["reviews"]:
                review_messages.append(mongo_store_pb2.ReviewData(
                    asin=asin,
                    product_name=result["product_name"],
                    reviewer_name=review["reviewer_name"],
                    review_text=review["review_text"],
                    url=amazon_url,
                    authenticity=review["classification"],
                    relevance_score=review["relevance_score"] / 100
                ))
            
            reviews_resp = stub.SaveReviews(
                mongo_store_pb2.SaveReviewsRequest(reviews=review_messages)
            )
            print(f"[SCHEDULER] Saved reviews: {reviews_resp.upserted} new, {reviews_resp.modified} updated", flush=True)
            
            # Save product
            rec = result["recommendation"]
            bd = rec["breakdown"]
            
            max_points = mongo_store_pb2.RecommendationBreakdown.MaxPoints(**bd["max_points"])
            weights = mongo_store_pb2.RecommendationBreakdown.Weights(**bd["weights"])
            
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
            print(f"[SCHEDULER] Saved product: new={product_resp.is_new}, success={product_resp.success}", flush=True)
            
            return {
                "success": True,
                "reviews_saved": reviews_resp.upserted + reviews_resp.modified,
                "product_is_new": product_resp.is_new
            }
            
    except grpc.RpcError as e:
        print(f"[SCHEDULER ERROR] gRPC error: {e.code()} - {e.details()}", flush=True)
        return {"success": False, "error": f"Database error: {e.details()}"}
    except Exception as e:
        print(f"[SCHEDULER ERROR] Unexpected error: {str(e)}", flush=True)
        return {"success": False, "error": f"Unexpected error: {str(e)}"}

# ============ Scheduler-specific functions ============

def process_url(url):
    """Process a single URL - scrape, analyze, and update"""
    try:
        print(f"[SCHEDULER] Processing {url}...", flush=True)
        
        # Extract ASIN
        asin = extract_asin_from_url(url)
        if not asin:
            print(f"[SCHEDULER] ⚠️ Could not extract ASIN from {url}", flush=True)
            return
        
        # Scrape
        product_name, reviews, feature_bullets, total_reviews, average_rating, asin = get_amazon_reviews(url)
        
        if not reviews or len(reviews) == 0:
            print(f"[SCHEDULER] ⚠️ No reviews found for {url}", flush=True)
            return
        
        print(f"[SCHEDULER] Scraped {len(reviews)} reviews for {product_name}", flush=True)
        
        # Analyze (classification + relevance)
        authentic_reviews_score, relevance_score = score_reviews(reviews, feature_bullets)
        
        # Calculate recommendation
        recommendation_result = calculate_enhanced_recommendation(
            authentic_reviews_score,
            relevance_score,
            average_rating,
            len(reviews),
            total_reviews
        )
        
        # Build result dict
        result = {
            "authentic_reviews_score": authentic_reviews_score,
            "relevance_score": relevance_score,
            "product_name": product_name,
            "reviews": reviews,
            "recommendation": recommendation_result,
            "total_reviews": total_reviews,
            "average_rating": average_rating,
            "last_updated": datetime.utcnow().isoformat()
        }
        
        # Save to database
        save_result = save_analysis_to_db(asin, url, feature_bullets, result)
        if save_result["success"]:
            print(f"[SCHEDULER] ✓ Updated database for {asin}", flush=True)
        else:
            print(f"[SCHEDULER] ✗ Database save failed: {save_result.get('error')}", flush=True)
            return
        
        # Update cache (24 hour TTL)
        set_in_cache(url, result, ttl=86400)
        print(f"[SCHEDULER] ✓ Updated cache for {url}", flush=True)
        
        print(f"[SCHEDULER] ✅ Successfully updated {asin} ({product_name})", flush=True)
        
    except grpc.RpcError as e:
        print(f"[SCHEDULER ERROR] gRPC error for {url}: {e.code()} - {e.details()}", flush=True)
    except Exception as e:
        print(f"[SCHEDULER ERROR] Failed to process {url}: {str(e)}", flush=True)
        import traceback
        traceback.print_exc()

def refresh_all_products():
    """Refresh all monitored products"""
    print("=" * 70, flush=True)
    print(f"[SCHEDULER] Starting daily refresh at {datetime.now()}", flush=True)
    print(f"[SCHEDULER] Monitoring {len(MONITORED_URLS)} products", flush=True)
    print("=" * 70, flush=True)
    
    for i, url in enumerate(MONITORED_URLS, 1):
        print(f"\n[SCHEDULER] [{i}/{len(MONITORED_URLS)}] Processing {url}...", flush=True)
        process_url(url)
        # Rate limiting: delay between products
        if i < len(MONITORED_URLS):
            time.sleep(3)
    
    print("=" * 70, flush=True)
    print(f"[SCHEDULER] Daily refresh complete at {datetime.now()}", flush=True)
    print("=" * 70, flush=True)

def main():
    """Run scheduler"""
    print("[SCHEDULER] Scheduler service starting...", flush=True)
    print(f"[SCHEDULER] Monitoring {len(MONITORED_URLS)} products", flush=True)
    print(f"[SCHEDULER] Scheduled refresh: daily at 00:00 (midnight)", flush=True)
    wait_for_all_services()

    # Schedule daily at midnight
    schedule.every().day.at("00:00").do(refresh_all_products)
    
    # Optional: Run once on startup
    print("[SCHEDULER] Running initial refresh on startup...", flush=True)
    refresh_all_products()
    
    # Keep scheduler running
    print("[SCHEDULER] Scheduler is now running. Waiting for scheduled jobs...", flush=True)
    while True:
        schedule.run_pending()
        time.sleep(60)  # Check every minute

if __name__ == "__main__":
    main()
