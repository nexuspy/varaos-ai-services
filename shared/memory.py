import json
import logging
from typing import List, Dict, Any
from shared.cache import cache_manager

logger = logging.getLogger(__name__)

class MemoryContextManager:
    """Redis-backed conversational memory with DB persistence fallback"""

    MEMORY_TTL = 6 * 3600  # 6 hours
    MAX_MESSAGES = 15

    def _key(self, session_id: str):
        return f"memory:{session_id}"

    def add_message(self, session_id: str, role: str, content: str):
        """Append message to Redis memory queue"""
        try:
            key = self._key(session_id)
            existing = cache_manager.redis_client.lrange(key, 0, -1) if cache_manager.redis_client else []

            message = json.dumps({"role": role, "content": content})
            if cache_manager.redis_client:
                cache_manager.redis_client.rpush(key, message)
                cache_manager.redis_client.expire(key, self.MEMORY_TTL)
                if len(existing) >= self.MAX_MESSAGES:
                    cache_manager.redis_client.lpop(key)  # trim oldest
            else:
                cache_manager._in_memory_set(key, existing + [message], self.MEMORY_TTL)

        except Exception as e:
            logger.error(f"Error adding message to memory: {e}")

    def get_context(self, session_id: str) -> List[Dict[str, Any]]:
        """Retrieve recent memory context"""
        try:
            if cache_manager.redis_client:
                raw_msgs = cache_manager.redis_client.lrange(self._key(session_id), 0, -1)
                return [json.loads(m) for m in raw_msgs] if raw_msgs else []
            else:
                raw = cache_manager._in_memory_get(self._key(session_id))
                return [json.loads(m) for m in raw] if raw else []
        except Exception as e:
            logger.error(f"Error retrieving memory context: {e}")
            return []

    def rehydrate_from_db(self, session_id: str, db_messages: List[Dict[str, Any]]):
        """Rehydrate Redis memory from DB if cache is empty"""
        try:
            if not db_messages:
                return
            key = self._key(session_id)
            serialized = [json.dumps({"role": m["sender"], "content": m["content"]}) for m in db_messages[-self.MAX_MESSAGES:]]
            if cache_manager.redis_client:
                cache_manager.redis_client.delete(key)
                cache_manager.redis_client.rpush(key, *serialized)
                cache_manager.redis_client.expire(key, self.MEMORY_TTL)
        except Exception as e:
            logger.error(f"Error rehydrating memory: {e}")

memory_context = MemoryContextManager()
