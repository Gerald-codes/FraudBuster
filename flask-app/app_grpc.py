from flask import Flask, render_template, request
import grpc
import review_classifier_pb2
import review_classifier_pb2_grpc
import relevance_scorer_pb2
import relevance_scorer_pb2_grpc
from redis_helper import get_from_cache, set_in_cache
import json
import os
from scraper import scrape_amazon_reviews

app = Flask(__name__)

# gRPC connection settings
REVIEW_SERVICE_HOST= os.getenv('REVIEW_SERVICE_HOST', 'localhost')
REVIEW_SERVICE_PORT = os.getenv('REVIEW_SERVICE_PORT', '50051')

RELEVANCE_SERVICE_HOST = os.getenv('RELEVANCE_SERVICE_HOST', 'localhost')
RELEVANCE_SERVICE_PORT = os.getenv('RELEVANCE_SERVICE_PORT', '50052')

def get_grpc_channel():
    """Create a gRPC channel to the BERT service"""
    return grpc.insecure_channel(f'{REVIEW_SERVICE_HOST}:{REVIEW_SERVICE_PORT}')

def get_relevance_grpc_channel():
    """Create a gRPC channel to the relevance scorer service"""
    return grpc.insecure_channel(f'{RELEVANCE_SERVICE_HOST}:{RELEVANCE_SERVICE_PORT}')

@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        amazon_url = request.form["amazon_url"]
        
        # Check if data exists in Redis first
        cached_result = get_from_cache(amazon_url)
        
        if cached_result:
            result = json.loads(cached_result)
            print("Result found: using cached result")
            return render_template("index.html", result=result)
        else:
            # If not in cache, scrape and process
            product_name, scraped_reviews, feature_bullets = get_amazon_reviews(amazon_url)
            authentic_reviews_score, relevance_score = score_reviews(scraped_reviews, feature_bullets)
           
            result = {
                "authentic_reviews_score": authentic_reviews_score,
                "relevance_score": relevance_score,
                "product_name": product_name,
                "reviews": scraped_reviews
            }

            # Store the result in Redis cache
            set_in_cache(amazon_url, result, ttl=3600)
            
            return render_template("index.html", result=result)

    return render_template("index.html", result=None)

def get_amazon_reviews(url):
    """Scrape Amazon reviews"""
    reviews = scrape_amazon_reviews(url)
    return reviews['product_name'], reviews['reviews'], reviews['feature_bullets']

def classify_fake_review(review_text):
    """Classify review using gRPC call to BERT service"""
    try:
        with get_grpc_channel() as channel:
            stub = review_classifier_pb2_grpc.ReviewClassifierStub(channel)
            request = review_classifier_pb2.ReviewRequest(review_text=review_text)
            response = stub.ClassifyReview(request)
            return response.classification
    except grpc.RpcError as e:
        print(f"gRPC error: {e.code()}: {e.details()}")
        return 'Unknown'  # Fallback if service is unavailable

def score_reviews(reviews, feature_bullets):
    """Score reviews for authenticity and relevance"""
    total_relevance_score = 0
    original_reviews = 0
    total_reviews = len(reviews)
    
    for review in reviews:
        review_text = review['review_text']
        
        # Classify using gRPC
        review['classification'] = classify_fake_review(review_text)
        
        if review['classification'] == 'Original':
            original_reviews += 1
        
        # Calculate relevance score using gRPC
        relevance_score = calculate_relevance_score(review_text, feature_bullets) * 100
        review['relevance_score'] = round(relevance_score, 2)
        total_relevance_score += relevance_score

    # Calculate scores
    authentic_reviews_score = (original_reviews / total_reviews) * 100 if total_reviews > 0 else 0
    average_relevance_score = total_relevance_score / total_reviews if total_reviews > 0 else 0

    return round(authentic_reviews_score, 2), round(average_relevance_score, 2)


def calculate_relevance_score(review_text, feature_bullets):
    """Calculate relevance using gRPC call to relevance service"""
    try:
        with get_relevance_grpc_channel() as channel:
            stub = relevance_scorer_pb2_grpc.RelevanceScorerStub(channel)
            request = relevance_scorer_pb2.RelevanceRequest(
                review_text=review_text,
                feature_bullets=feature_bullets
            )
            response = stub.CalculateRelevance(request)
            return response.relevance_score
    except grpc.RpcError as e:
        print(f"gRPC error: {e.code()}: {e.details()}")
        return 0.0  # Fallback

if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5000, debug=True)