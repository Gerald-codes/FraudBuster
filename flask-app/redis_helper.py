# redis_helper.py
import redis
import json
import os

redis_host = os.getenv('REDIS_HOST', 'redis')
redis_port = int(os.getenv('REDIS_PORT', 6379))
# Setup Redis connection
redis_client = redis.StrictRedis(host='redis', port=6379, db=0, decode_responses=True)

# Function to check if data exists in the cache
def get_from_cache(key):
    return redis_client.get(key)

# Function to store data in the cache with an expiration time
def set_in_cache(key, value, ttl=3600):
    # Serialize the dictionary into a valid JSON string before storing it in Redis
    redis_client.setex(key, ttl, json.dumps(value))  # json.dumps ensures the data is a valid JSON string

# Function to delete data from the cache
def delete_from_cache(key):
    redis_client.delete(key)
