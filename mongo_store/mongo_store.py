# =============================================
# FILE: mongo_store.py  (gRPC SERVER — inbound only)
# =============================================
#!/usr/bin/env python3
"""
MongoDB gRPC writer service (inbound-only).
- Exposes ReviewDatabase.SaveReviews
- Initializes DB/collection (schema + indexes) on start
- **No outbound gRPC**; only talks to MongoDB locally

ENV (defaults shown):
  MONGO_URI=mongodb://localhost:27017
  MONGO_DB=reviews_db
  DATABASE_SERVICE_HOST=0.0.0.0
  DATABASE_SERVICE_PORT=50052
"""
import os
import time
from datetime import datetime
from concurrent import futures

import grpc
from pymongo import MongoClient, ASCENDING, TEXT, UpdateOne, errors

import mongo_store_pb2
import mongo_store_pb2_grpc


def ensure_reviews_collection(db):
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
                "source": {"bsonType": ["string", "null"]},
                "scraped_at": {"bsonType": ["date", "null"]},
                "url": {"bsonType": ["string", "null"]},
            },
            "additionalProperties": True,
        }
    }

    if name not in db.list_collection_names():
        print(f"[mongo] [create] collection '{name}'")
        db.create_collection(name, validator=schema)
    else:
        print(f"[mongo] [exists] collection '{name}'")
        try:
            db.command("collMod", name, validator=schema)
            print(f"[mongo] [update] validator on '{name}'")
        except errors.OperationFailure as e:
            print(f"[mongo] [skip] validator update not applied: {getattr(e, 'details', {}).get('errmsg', str(e))}")

    coll = db[name]
    coll.create_index([("asin", ASCENDING)], name="asin", background=True)
    coll.create_index(
        [("asin", ASCENDING), ("reviewer_name", ASCENDING), ("review_text", ASCENDING)],
        name="uniq_asin_reviewer_text", unique=True, background=True
    )
    coll.create_index([("product_name", TEXT), ("review_text", TEXT)], name="text_search", background=True)


class ReviewDatabaseServicer(mongo_store_pb2_grpc.ReviewDatabaseServicer):
    def __init__(self):
        self.mongo_uri = os.getenv("MONGO_URI", "mongodb://localhost:27017")
        self.db_name = os.getenv("MONGO_DB", "reviews_db")
        self._client = MongoClient(self.mongo_uri, serverSelectionTimeoutMS=5000)
        self._client.admin.command("ping")
        self._db = self._client[self.db_name]
        ensure_reviews_collection(self._db)
        self._coll = self._db["reviews"]

    def SaveReviews(self, request, context):
        now = datetime.utcnow()
        ops = []
        for r in request.reviews:
            if not (r.asin and r.product_name and r.reviewer_name and r.review_text):
                continue
            ops.append(UpdateOne(
                {"asin": r.asin, "reviewer_name": r.reviewer_name, "review_text": r.review_text},
                {"$set": {"product_name": r.product_name, "url": r.url, "source": "amazon", "scraped_at": now}},
                upsert=True,
            ))

        if not ops:
            return mongo_store_pb2.SaveReviewsResponse(success=True, error="nothing to write", matched=0, modified=0, upserted=0)

        try:
            result = self._coll.bulk_write(ops, ordered=False)
            upserts = len(result.upserted_ids or {})
            return mongo_store_pb2.SaveReviewsResponse(
                success=True,
                error="",
                matched=result.matched_count,
                modified=result.modified_count,
                upserted=upserts,
            )
        except errors.BulkWriteError as e:
            write_errs = e.details.get("writeErrors", [])
            non_dup = [we for we in write_errs if we.get("code") != 11000]
            if non_dup:
                return mongo_store_pb2.SaveReviewsResponse(success=False, error=str(e))
            dup_count = len(write_errs) - len(non_dup)
            return mongo_store_pb2.SaveReviewsResponse(success=True, error=f"{dup_count} duplicate(s) skipped")


def serve():
    host = os.getenv("DATABASE_SERVICE_HOST", "0.0.0.0")
    port = int(os.getenv("DATABASE_SERVICE_PORT", "50052"))
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    mongo_store_pb2_grpc.add_ReviewDatabaseServicer_to_server(ReviewDatabaseServicer(), server)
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

