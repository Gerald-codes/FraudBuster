# redis_helper.py
import redis
import json
import os

redis_host = os.getenv('REDIS_HOST', 'redis')
redis_port = int(os.getenv('REDIS_PORT', 6379))
# Setup Redis connection
redis_client = redis.StrictRedis(host=redis_host, port=redis_port, db=0, decode_responses=True)

# Function to check if data exists in the cache
def get_from_cache(key):
    return redis_client.get(key)

def get_redis_client():
    """
    Get Redis client connection for health checks
    Returns a new Redis client instance
    """
    return redis.StrictRedis(
        host=redis_host,
        port=redis_port,
        db=0,
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=2
    )

# Function to store data in the cache with an expiration time
def set_in_cache(key, value, ttl=3600):
    # Serialize the dictionary into a valid JSON string before storing it in Redis
    redis_client.setex(key, ttl, json.dumps(value))  # json.dumps ensures the data is a valid JSON string

def get_recent_products():
    """
    Get ALL cached products
    Returns list of full result dicts (everything you want)
    """
    try:
        # Get all keys
        keys = redis_client.scan_iter("*")
        
        products = []
        for key in keys:
            try:
                cached_data = redis_client.get(key)
                if cached_data:
                    # Parse JSON to dict
                    result = json.loads(cached_data)
                    # Add URL to the result
                    result['url'] = key
                    products.append(result)
            except json.JSONDecodeError:
                # Skip if not valid JSON
                continue
        
        print(f"[REDIS] Retrieved {len(products)} cached products")
        return products
    except Exception as e:
        print(f"[REDIS] Error: {e}")
        return []# Function to delete data from the cache
def delete_from_cache(key):
    redis_client.delete(key)
