import redis
import json
import time
from typing import Optional, Dict, Any, List
import logging
from config import config

logger = logging.getLogger(__name__)

class CacheManager:
    """Upstash Redis-based cache manager for AI services with in-memory fallback"""
    
    def __init__(self):
        self.redis_client = None
        self.in_memory_cache = {}  # In-memory fallback cache
        self._initialize_upstash_redis()
    
    def _initialize_upstash_redis(self):
        """Initialize Upstash Redis connection"""
        try:
            # Check for Upstash Redis URL first (recommended for serverless)
            redis_url = config.UPSTASH_REDIS_URL
            
            if redis_url:
                # Parse Upstash Redis URL (format: redis://username:password@host:port)
                self.redis_client = redis.from_url(
                    redis_url,
                    decode_responses=True,
                    socket_connect_timeout=5,
                    socket_timeout=5,
                    retry_on_timeout=True,
                    health_check_interval=30
                )
                # Test connection
                self.redis_client.ping()
                logger.info("Upstash Redis connection established")
                return
            
            # Fallback to individual Upstash Redis credentials
            if config.UPSTASH_REDIS_HOST and config.UPSTASH_REDIS_TOKEN:
                self.redis_client = redis.Redis(
                    host=config.UPSTASH_REDIS_HOST,
                    port=config.UPSTASH_REDIS_PORT or 6379,
                    password=config.UPSTASH_REDIS_TOKEN,
                    ssl=True,  # Upstash requires SSL
                    decode_responses=True,
                    socket_connect_timeout=5,
                    socket_timeout=5,
                    retry_on_timeout=True,
                    health_check_interval=30
                )
                # Test connection
                self.redis_client.ping()
                logger.info("Upstash Redis connection established")
                return
            
            # Fallback to local Redis for development
            if config.REDIS_HOST:
                self.redis_client = redis.Redis(
                    host=config.REDIS_HOST,
                    port=config.REDIS_PORT or 6379,
                    db=config.REDIS_DB or 0,
                    password=config.REDIS_PASSWORD,
                    decode_responses=True,
                    socket_connect_timeout=2,
                    socket_timeout=2
                )
                # Test connection
                self.redis_client.ping()
                logger.info("Local Redis connection established")
                return
                
        except Exception as e:
            logger.warning(f"Redis connection failed: {e}. Using in-memory fallback.")
            self.redis_client = None
        
        if not self.redis_client:
            logger.info("No Redis configuration found. Using in-memory cache only.")
    
    def _get_key(self, prefix: str, identifier: str) -> str:
        """Generate a consistent cache key"""
        return f"{prefix}:{identifier}"
    
    def _in_memory_set(self, key: str, value: Any, ttl: int = 3600):
        """Set value in in-memory cache with TTL"""
        expiry = time.time() + ttl
        self.in_memory_cache[key] = {"value": value, "expiry": expiry}
    
    def _in_memory_get(self, key: str) -> Optional[Any]:
        """Get value from in-memory cache if not expired"""
        if key in self.in_memory_cache:
            item = self.in_memory_cache[key]
            if time.time() < item["expiry"]:
                return item["value"]
            else:
                del self.in_memory_cache[key]
        return None
    
    def set_user_tokens(self, user_id: str, tokens_used: int, model: str) -> bool:
        """Cache user token usage for rate limiting"""
        try:
            if self.redis_client:
                key = self._get_key("tokens", user_id)
                data = {
                    "tokens_used": tokens_used,
                    "model": model,
                    "timestamp": time.time(),
                    "date": time.strftime("%Y-%m-%d")
                }
                
                # Store daily token usage
                daily_key = f"{key}:{time.strftime('%Y-%m-%d')}"
                self.redis_client.setex(daily_key, 86400, json.dumps(data))  # 24 hours
                
                # Update total usage
                total_key = f"{key}:total"
                total_data = self.redis_client.get(total_key)
                if total_data:
                    total = json.loads(total_data)
                    total["tokens_used"] += tokens_used
                else:
                    total = {"tokens_used": tokens_used, "model": model}
                
                self.redis_client.set(total_key, json.dumps(total))
                return True
            else:
                # Fallback to in-memory cache
                key = self._get_key("tokens", user_id)
                data = {
                    "tokens_used": tokens_used,
                    "model": model,
                    "timestamp": time.time(),
                    "date": time.strftime("%Y-%m-%d")
                }
                self._in_memory_set(f"{key}:{time.strftime('%Y-%m-%d')}", data, 86400)
                return True
            
        except Exception as e:
            logger.error(f"Error setting user tokens: {e}")
            return False
    
    def get_user_tokens(self, user_id: str, date: Optional[str] = None) -> Dict[str, Any]:
        """Get user token usage"""
        try:
            if self.redis_client:
                if date:
                    key = self._get_key("tokens", f"{user_id}:{date}")
                else:
                    key = self._get_key("tokens", f"{user_id}:total")
                
                data = self.redis_client.get(key)
                return json.loads(data) if data else {"tokens_used": 0, "model": "unknown"}
            else:
                # Fallback to in-memory cache
                if date:
                    key = self._get_key("tokens", f"{user_id}:{date}")
                else:
                    key = self._get_key("tokens", f"{user_id}:total")
                
                data = self._in_memory_get(key)
                return data if data else {"tokens_used": 0, "model": "unknown"}
            
        except Exception as e:
            logger.error(f"Error getting user tokens: {e}")
            return {"tokens_used": 0, "model": "unknown"}
    
    def cache_conversation(self, user_id: str, conversation_id: str, data: Dict[str, Any]) -> bool:
        """Cache conversation state"""
        try:
            if self.redis_client:
                key = self._get_key("conversation", f"{user_id}:{conversation_id}")
                self.redis_client.setex(key, 3600, json.dumps(data))  # 1 hour
                return True
            else:
                # Fallback to in-memory cache
                key = self._get_key("conversation", f"{user_id}:{conversation_id}")
                self._in_memory_set(key, data, 3600)
                return True
            
        except Exception as e:
            logger.error(f"Error caching conversation: {e}")
            return False
    
    def get_conversation(self, user_id: str, conversation_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve cached conversation"""
        try:
            if self.redis_client:
                key = self._get_key("conversation", f"{user_id}:{conversation_id}")
                data = self.redis_client.get(key)
                return json.loads(data) if data else None
            else:
                # Fallback to in-memory cache
                key = self._get_key("conversation", f"{user_id}:{conversation_id}")
                return self._in_memory_get(key)
            
        except Exception as e:
            logger.error(f"Error getting conversation: {e}")
            return None
    
    def set_rate_limit(self, user_id: str, window: int = 3600) -> bool:
        """Set rate limiting for user"""
        try:
            if self.redis_client:
                key = self._get_key("rate_limit", user_id)
                current = self.redis_client.get(key)
                
                if current:
                    count = int(current) + 1
                else:
                    count = 1
                
                self.redis_client.setex(key, window, count)
                return True
            else:
                # Fallback to in-memory cache
                key = self._get_key("rate_limit", user_id)
                current = self._in_memory_get(key)
                
                if current:
                    count = int(current) + 1
                else:
                    count = 1
                
                self._in_memory_set(key, count, window)
                return True
            
        except Exception as e:
            logger.error(f"Error setting rate limit: {e}")
            return False
    
    def check_rate_limit(self, user_id: str, max_requests: int = 100) -> bool:
        """Check if user has exceeded rate limit"""
        try:
            if self.redis_client:
                key = self._get_key("rate_limit", user_id)
                current = self.redis_client.get(key)
                
                if current:
                    return int(current) < max_requests
                return True
            else:
                # Fallback to in-memory cache
                key = self._get_key("rate_limit", user_id)
                current = self._in_memory_get(key)
                
                if current:
                    return int(current) < max_requests
                return True
            
        except Exception as e:
            logger.error(f"Error checking rate limit: {e}")
            return True
    
    def clear_user_data(self, user_id: str) -> bool:
        """Clear all cached data for a user"""
        try:
            if self.redis_client:
                # Get all keys for user
                pattern = f"*:{user_id}:*"
                keys = self.redis_client.keys(pattern)
                
                if keys:
                    self.redis_client.delete(*keys)
                
                return True
            else:
                # Clear in-memory cache for user
                keys_to_remove = [k for k in self.in_memory_cache.keys() if f":{user_id}:" in k]
                for key in keys_to_remove:
                    del self.in_memory_cache[key]
                return True
            
        except Exception as e:
            logger.error(f"Error clearing user data: {e}")
            return False
    
    def get_cache_status(self) -> Dict[str, Any]:
        """Get cache status information"""
        cache_type = "Unknown"
        if self.redis_client:
            if hasattr(self.redis_client, 'connection_pool') and hasattr(self.redis_client.connection_pool, 'connection_kwargs'):
                conn_kwargs = self.redis_client.connection_pool.connection_kwargs
                if conn_kwargs.get('ssl'):
                    cache_type = "Upstash Redis (SSL)"
                else:
                    cache_type = "Local Redis"
            else:
                cache_type = "Redis"
        
        return {
            "redis_connected": self.redis_client is not None,
            "in_memory_cache_size": len(self.in_memory_cache),
            "cache_type": cache_type,
            "upstash_enabled": self.redis_client is not None and hasattr(self.redis_client, 'connection_pool') and 
                              hasattr(self.redis_client.connection_pool, 'connection_kwargs') and 
                              self.redis_client.connection_pool.connection_kwargs.get('ssl', False)
        }

# Global cache instance
cache_manager = CacheManager() 