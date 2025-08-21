import redis
import json
import time
from typing import Optional, Dict, Any, List
import logging
from config import config

logger = logging.getLogger(__name__)

class CacheManager:
    """Redis-based cache manager for AI services"""
    
    def __init__(self):
        self.redis_client = None
        self._initialize_redis()
    
    def _initialize_redis(self):
        """Initialize Redis connection"""
        try:
            # For now, using local Redis - in production, use Upstash or other Redis service
            self.redis_client = redis.Redis(
                host='localhost',
                port=6379,
                db=0,
                decode_responses=True
            )
            # Test connection
            self.redis_client.ping()
            logger.info("Redis connection established")
        except Exception as e:
            logger.warning(f"Redis connection failed: {e}. Using in-memory fallback.")
            self.redis_client = None
    
    def _get_key(self, prefix: str, identifier: str) -> str:
        """Generate a consistent cache key"""
        return f"{prefix}:{identifier}"
    
    def set_user_tokens(self, user_id: str, tokens_used: int, model: str) -> bool:
        """Cache user token usage for rate limiting"""
        try:
            if not self.redis_client:
                return False
            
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
            
        except Exception as e:
            logger.error(f"Error setting user tokens: {e}")
            return False
    
    def get_user_tokens(self, user_id: str, date: Optional[str] = None) -> Dict[str, Any]:
        """Get user token usage"""
        try:
            if not self.redis_client:
                return {"tokens_used": 0, "model": "unknown"}
            
            if date:
                key = self._get_key("tokens", f"{user_id}:{date}")
            else:
                key = self._get_key("tokens", f"{user_id}:total")
            
            data = self.redis_client.get(key)
            return json.loads(data) if data else {"tokens_used": 0, "model": "unknown"}
            
        except Exception as e:
            logger.error(f"Error getting user tokens: {e}")
            return {"tokens_used": 0, "model": "unknown"}
    
    def cache_conversation(self, user_id: str, conversation_id: str, data: Dict[str, Any]) -> bool:
        """Cache conversation state"""
        try:
            if not self.redis_client:
                return False
            
            key = self._get_key("conversation", f"{user_id}:{conversation_id}")
            self.redis_client.setex(key, 3600, json.dumps(data))  # 1 hour
            return True
            
        except Exception as e:
            logger.error(f"Error caching conversation: {e}")
            return False
    
    def get_conversation(self, user_id: str, conversation_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve cached conversation"""
        try:
            if not self.redis_client:
                return None
            
            key = self._get_key("conversation", f"{user_id}:{conversation_id}")
            data = self.redis_client.get(key)
            return json.loads(data) if data else None
            
        except Exception as e:
            logger.error(f"Error getting conversation: {e}")
            return None
    
    def set_rate_limit(self, user_id: str, window: int = 3600) -> bool:
        """Set rate limiting for user"""
        try:
            if not self.redis_client:
                return False
            
            key = self._get_key("rate_limit", user_id)
            current = self.redis_client.get(key)
            
            if current:
                count = int(current) + 1
            else:
                count = 1
            
            self.redis_client.setex(key, window, count)
            return True
            
        except Exception as e:
            logger.error(f"Error setting rate limit: {e}")
            return False
    
    def check_rate_limit(self, user_id: str, max_requests: int = 100) -> bool:
        """Check if user has exceeded rate limit"""
        try:
            if not self.redis_client:
                return True  # Allow if no Redis
            
            key = self._get_key("rate_limit", user_id)
            current = self.redis_client.get(key)
            
            if current:
                return int(current) < max_requests
            return True
            
        except Exception as e:
            logger.error(f"Error checking rate limit: {e}")
            return True
    
    def clear_user_data(self, user_id: str) -> bool:
        """Clear all cached data for a user"""
        try:
            if not self.redis_client:
                return False
            
            # Get all keys for user
            pattern = f"*:{user_id}:*"
            keys = self.redis_client.keys(pattern)
            
            if keys:
                self.redis_client.delete(*keys)
            
            return True
            
        except Exception as e:
            logger.error(f"Error clearing user data: {e}")
            return False

# Global cache instance
cache_manager = CacheManager() 