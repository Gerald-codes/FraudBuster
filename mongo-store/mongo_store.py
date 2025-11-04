#!/usr/bin/env python3
import os
import time
from datetime import datetime
from concurrent import futures

import grpc
from pymongo import MongoClient, ASCENDING, DESCENDING, TEXT, UpdateOne, errors

import mongo_store_pb2
import mongo_store_pb2_grpc


def ensure_products_collection(db):
    """Products collection for aggregate analysis"""
    name = "products"
    schema = {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["asin", "product_name"],
            "properties": {
                "asin": {"bsonType": "string"},
                "product_name": {"bsonType": "string"},
                "url": {"bsonType": "string"},
                "amazon_rating": {"bsonType": "double"},
                "amazon_total_reviews": {"bsonType": "int"},
                "feature_bullets": {"bsonType": "array"},
                "analysis": {"bsonType": "object"},
                "last_analyzed_at": {"bsonType": "date"}
            },
            "additionalProperties": True
        }
    }
    
    if name not in db.list_collection_names():
        print(f"[mongo] [create] collection '{name}'")
        db.create_collection(name, validator=schema)
    
    coll = db[name]
    coll.create_index([("asin", ASCENDING)], name="asin", unique=True, background=True)
    coll.create_index([("last_analyzed_at", DESCENDING)], name="last_analyzed", background=True)


def ensure_reviews_collection(db):
    """Reviews collection for individual review analysis"""
    name = "reviews"
    schema = {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["asin", "product_name", "reviewer_name", "review_text"],
            "properties": {
                "asin": {"bsonType": "string"},
                "product_name": {"bsonType": "string"},
                "reviewer_name": {"bsonType": "string"},
                "review_text": {"bsonType": "string"},
                "url": {"bsonType": ["string", "null"]},
                "authenticity": {"bsonType": "string"},
                "relevance_score": {"bsonType": "double"},
                "scraped_at": {"bsonType": "date"}
            },
            "additionalProperties": True
        }
    }
    
    if name in db.list_collection_names():
        coll = db[name]
        # Drop all indexes except _id
        coll.drop_indexes()
        print(f"[mongo] [dropped] all indexes on '{name}'")
    else:
        print(f"[mongo] [create] collection '{name}'")
        db.create_collection(name)
    
    coll = db[name]
    coll.create_index(
        [("asin", ASCENDING), ("reviewer_name", ASCENDING), ("review_text", ASCENDING)],
        name="unique_review", unique=True, background=True
    )
    coll.create_index([("asin", ASCENDING)], name="asin", background=True)
    coll.create_index([("authenticity", ASCENDING)], name="authenticity", background=True)


class ReviewDatabaseServicer(mongo_store_pb2_grpc.ReviewDatabaseServicer):
    def __init__(self):
        self.mongo_uri = os.getenv("MONGO_URI", "mongodb://localhost:27017")
        self.db_name = os.getenv("MONGO_DB", "reviews_db")
        self._client = MongoClient(self.mongo_uri, serverSelectionTimeoutMS=5000)
        self._client.admin.command("ping")
        self._db = self._client[self.db_name]
        
        ensure_products_collection(self._db)
        ensure_reviews_collection(self._db)
        
        self._products_coll = self._db["products"]
        self._reviews_coll = self._db["reviews"]
    
    def SaveReviews(self, request, context):
        """Save individual reviews with AI scores"""
        print(f"[MONGO-STORE] SaveReviews called", flush=True)
        print(f"[MONGO-STORE] Reviews received: {len(request.reviews)}", flush=True)
        
        now = datetime.utcnow()
        ops = []
        
        for i, r in enumerate(request.reviews):
            print(f"[MONGO-STORE] Processing review {i+1}", flush=True)
            print(f"  - ASIN: {r.asin}", flush=True)
            print(f"  - Product: {r.product_name}", flush=True)
            print(f"  - Reviewer: {r.reviewer_name}", flush=True)
            print(f"  - Text length: {len(r.review_text)}", flush=True)
            print(f"  - Authenticity: {r.authenticity}", flush=True)
            print(f"  -  Relevancy: {r.relevance_score}", flush=True)
            
            if not (r.asin and r.product_name and r.reviewer_name and r.review_text):
                print(f"[MONGO-STORE] ⚠️ Review {i+1} missing required fields, skipping", flush=True)
                continue
            
            ops.append(UpdateOne(
                {
                    "asin": r.asin,
                    "reviewer_name": r.reviewer_name,
                    "review_text": r.review_text
                },
                {
                    "$set": {
                        "product_name": r.product_name,
                        "url": r.url,
                        "authenticity": r.authenticity,
                        "relevance_score": r.relevance_score,
                        "source": "amazon",
                        "analyzed_at": now
                    },
                    "$setOnInsert": {
                        "scraped_at": now
                    }
                },
                upsert=True
            ))
            print(f"[MONGO-STORE] ✓ Review {i+1} added to batch", flush=True)
        
        print(f"[MONGO-STORE] Total operations to execute: {len(ops)}", flush=True)
        
        if not ops:
            print(f"[MONGO-STORE] No operations to execute, returning", flush=True)
            return mongo_store_pb2.SaveReviewsResponse(
                success=True, error="nothing to write", matched=0, modified=0, upserted=0
            )
        
        try:
            print(f"[MONGO-STORE] Executing bulk_write...", flush=True)
            result = self._reviews_coll.bulk_write(ops, ordered=False)
            print(f"[MONGO-STORE] bulk_write completed:", flush=True)
            print(f"  - matched_count: {result.matched_count}", flush=True)
            print(f"  - modified_count: {result.modified_count}", flush=True)
            print(f"  - upserted_ids: {len(result.upserted_ids or {})}", flush=True)
            
            upserts = len(result.upserted_ids or {})
            return mongo_store_pb2.SaveReviewsResponse(
                success=True,
                error="",
                matched=result.matched_count,
                modified=result.modified_count,
                upserted=upserts
            )
        except errors.BulkWriteError as e:
            print(f"[MONGO-STORE] BulkWriteError occurred!", flush=True)
            print(f"  - Details: {e.details}", flush=True)
            write_errs = e.details.get("writeErrors", [])
            non_dup = [we for we in write_errs if we.get("code") != 11000]
            if non_dup:
                print(f"[MONGO-STORE] Non-duplicate errors found: {non_dup}", flush=True)
                return mongo_store_pb2.SaveReviewsResponse(success=False, error=str(e))
            dup_count = len(write_errs) - len(non_dup)
            print(f"[MONGO-STORE] {dup_count} duplicates skipped", flush=True)
            return mongo_store_pb2.SaveReviewsResponse(
                success=True, error=f"{dup_count} duplicate(s) skipped"
            )
        except Exception as e:
            print(f"[MONGO-STORE] Unexpected error: {str(e)}", flush=True)
            import traceback
            traceback.print_exc()
            return mongo_store_pb2.SaveReviewsResponse(success=False, error=str(e))
        
        
    def SaveProductAnalysis(self, request, context):
        """Save product-level analysis"""
        p = request.product
        rec = p.recommendation
        bd = rec.breakdown
        now = datetime.utcnow()
        
        # Convert to MongoDB document
        analysis_doc = {
            "reviews_analyzed": p.reviews_analyzed,
            "authentic_percentage": p.authentic_percentage,
            "average_relevance_score": p.average_relevance_score,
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
                    "authenticity": bd.authenticity,
                    "relevance": bd.relevance,
                    "rating": bd.rating,
                    "volume": bd.volume,
                    "max_points": {
                        "authenticity": bd.max_points.authenticity,
                        "relevance": bd.max_points.relevance,
                        "rating": bd.max_points.rating,
                        "volume": bd.max_points.volume
                    },
                    "weights": {
                        "authenticity": bd.weights.authenticity,
                        "relevance": bd.weights.relevance,
                        "rating": bd.weights.rating,
                        "volume": bd.weights.volume
                    },
                    "authenticity_contribution": bd.authenticity_contribution,
                    "relevance_contribution": bd.relevance_contribution,
                    "rating_contribution": bd.rating_contribution,
                    "volume_boost": bd.volume_boost,
                    "confidence_multiplier": bd.confidence_multiplier
                }
            }
        }
        
        try:
            result = self._products_coll.update_one(
                {"asin": p.asin},
                {
                    "$set": {
                        "product_name": p.product_name,
                        "url": p.url,
                        "amazon_rating": p.amazon_rating,
                        "amazon_total_reviews": p.amazon_total_reviews,
                        "feature_bullets": list(p.feature_bullets),
                        "analysis": analysis_doc,
                        "last_analyzed_at": now
                    },
                    "$setOnInsert": {
                        "first_analyzed_at": now
                    }
                },
                upsert=True
            )
            
            is_new = result.upserted_id is not None
            return mongo_store_pb2.SaveProductAnalysisResponse(
                success=True, error="", is_new=is_new
            )
        except Exception as e:
            return mongo_store_pb2.SaveProductAnalysisResponse(
                success=False, error=str(e), is_new=False
            )
    def GetProduct(self, request, context):
        """Get product analysis by ASIN"""
        print(f"[MONGO-STORE] GetProduct called for ASIN: {request.asin}", flush=True)
        
        try:
            doc = self._products_coll.find_one({"asin": request.asin})
            
            if not doc:
                print(f"[MONGO-STORE] Product {request.asin} not found", flush=True)
                return mongo_store_pb2.GetProductResponse(found=False)
            
            print(f"[MONGO-STORE] Product {request.asin} found", flush=True)
            
            # Convert MongoDB document to protobuf
            analysis = doc["analysis"]
            rec = analysis["recommendation"]
            bd = rec["breakdown"]
            last_analyzed_at = doc.get("last_analyzed_at", "")
            if isinstance(last_analyzed_at, datetime):
                last_analyzed_at_string = last_analyzed_at.isoformat()
            # Build protobuf messages
            product = mongo_store_pb2.ProductAnalysisResult(
                asin=doc["asin"],
                product_name=doc["product_name"],
                url=doc["url"],
                amazon_rating=doc["amazon_rating"],
                amazon_total_reviews=doc["amazon_total_reviews"],
                feature_bullets=doc.get("feature_bullets", []),
                reviews_analyzed=analysis["reviews_analyzed"],
                authentic_percentage=analysis["authentic_percentage"],
                average_relevance_score=analysis["average_relevance_score"],
                last_analyzed_at = last_analyzed_at_string,
                recommendation=mongo_store_pb2.RecommendationResult(
                    score=rec["score"],
                    action=rec["action"],
                    recommendation=rec["recommendation"],
                    risk_level=mongo_store_pb2.RiskLevel(
                        level=rec["risk_level"]["level"],
                        icon=rec["risk_level"]["icon"]
                    ),
                    emoji=rec["emoji"],
                    color=rec["color"],
                    message=rec["message"],
                    overall_score=rec["overall_score"],
                    confidence=rec["confidence"],
                    volume_credibility=rec["volume_credibility"],
                    insights=rec["insights"],
                    adjustments=rec["adjustments"],
                    
                    breakdown=mongo_store_pb2.RecommendationBreakdown(
                        authenticity=bd["authenticity"],
                        relevance=bd["relevance"],
                        rating=bd["rating"],
                        volume=bd["volume"],
                        max_points=mongo_store_pb2.RecommendationBreakdown.MaxPoints(
                            **bd["max_points"]
                        ),
                        weights=mongo_store_pb2.RecommendationBreakdown.Weights(
                            **bd["weights"]
                        ),
                        authenticity_contribution=bd["authenticity_contribution"],
                        relevance_contribution=bd["relevance_contribution"],
                        rating_contribution=bd["rating_contribution"],
                        volume_boost=bd["volume_boost"],
                        confidence_multiplier=bd["confidence_multiplier"]
                    )
                )
            )
            
            return mongo_store_pb2.GetProductResponse(found=True, product=product)
            
        except Exception as e:
            print(f"[MONGO-STORE] GetProduct error: {str(e)}", flush=True)
            import traceback
            traceback.print_exc()
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return mongo_store_pb2.GetProductResponse(found=False)


    def GetReviews(self, request, context):
        """Get reviews by ASIN"""
        print(f"[MONGO-STORE] GetReviews called for ASIN: {request.asin}", flush=True)
        
        try:
            query = {"asin": request.asin}
            limit = request.limit if request.limit > 0 else 100
            
            cursor = self._reviews_coll.find(query).limit(limit)
            reviews = []
            
            for doc in cursor:
                            # Convert datetime to ISO string
                scraped_at = doc.get("scraped_at", "")
                if isinstance(scraped_at, datetime):
                    scraped_at_cleaned = scraped_at.isoformat()
                reviews.append(mongo_store_pb2.ReviewDataResult(
                    asin=doc["asin"],
                    product_name=doc["product_name"],
                    reviewer_name=doc["reviewer_name"],
                    review_text=doc["review_text"],
                    url=doc.get("url", ""),
                    authenticity=doc.get("authenticity", "Unknown"),
                    relevance_score=doc.get("relevance_score", 0.0),
                    scraped_at = scraped_at_cleaned
                ))
            
            total_count = self._reviews_coll.count_documents(query)
            
            print(f"[MONGO-STORE] Found {len(reviews)} reviews (total: {total_count})", flush=True)
            
            return mongo_store_pb2.GetReviewsResponse(
                reviews=reviews,
                total_count=total_count
            )
            
        except Exception as e:
            print(f"[MONGO-STORE] GetReviews error: {str(e)}", flush=True)
            import traceback
            traceback.print_exc()
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return mongo_store_pb2.GetReviewsResponse(reviews=[], total_count=0)


def serve():
    host = os.getenv("DATABASE_SERVICE_HOST", "0.0.0.0")
    port = int(os.getenv("DATABASE_SERVICE_PORT", "50052"))
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    mongo_store_pb2_grpc.add_ReviewDatabaseServicer_to_server(
        ReviewDatabaseServicer(), server
    )
    server.add_insecure_port(f"{host}:{port}")
    server.start()
    print(f"[grpc][mongo_store] serving on {host}:{port}")
    try:
        while True:
            time.sleep(86400)
    except KeyboardInterrupt:
        server.stop(0)


if __name__ == "__main__":
    serve()
