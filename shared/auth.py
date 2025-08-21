import os
import hashlib
import time
from typing import Optional, Dict, Any
from fastapi import HTTPException, Request
import logging
from config import config

logger = logging.getLogger(__name__)

class AuthManager:
    """Authentication manager for AI services"""
    
    def __init__(self):
        self.api_key = config.MICROSERVICE_API_KEY
        self.rate_limit_window = 3600  # 1 hour
        self.max_requests_per_window = 100
    
    def validate_api_key(self, api_key: str) -> bool:
        """Validate the provided API key"""
        if not self.api_key:
            logger.error("No API key configured on server")
            return False
        
        return api_key == self.api_key
    
    def extract_user_id(self, request: Request) -> Optional[str]:
        """Extract user ID from request headers or query params"""
        # Try to get user ID from headers
        user_id = request.headers.get("x-user-id")
        if user_id:
            return user_id
        
        # Try to get from query params
        user_id = request.query_params.get("user_id")
        if user_id:
            return user_id
        
        # Generate anonymous user ID based on IP
        client_ip = self._get_client_ip(request)
        if client_ip:
            return f"anon_{hashlib.md5(client_ip.encode()).hexdigest()[:8]}"
        
        return "unknown_user"
    
    def _get_client_ip(self, request: Request) -> Optional[str]:
        """Get client IP address from request"""
        try:
            # Check for forwarded headers first
            forwarded_for = request.headers.get("x-forwarded-for")
            if forwarded_for:
                return forwarded_for.split(",")[0].strip()
            
            # Check for real IP header
            real_ip = request.headers.get("x-real-ip")
            if real_ip:
                return real_ip
            
            # Fallback to client host
            if hasattr(request, "client") and request.client:
                return request.client.host
            
            return None
        except Exception as e:
            logger.error(f"Error getting client IP: {e}")
            return None
    
    def validate_request(self, request: Request) -> Dict[str, Any]:
        """Validate the incoming request and return user context"""
        # Check API key
        api_key = request.headers.get("x-api-key")
        if not api_key:
            raise HTTPException(status_code=401, detail="Missing API key")
        
        if not self.validate_api_key(api_key):
            raise HTTPException(status_code=401, detail="Invalid API key")
        
        # Extract user ID
        user_id = self.extract_user_id(request)
        
        # Check rate limiting
        if not self._check_rate_limit(user_id):
            raise HTTPException(
                status_code=429, 
                detail="Rate limit exceeded. Please try again later."
            )
        
        return {
            "user_id": user_id,
            "authenticated": True,
            "timestamp": time.time()
        }
    
    def _check_rate_limit(self, user_id: str) -> bool:
        """Check if user has exceeded rate limit"""
        # This is a simple in-memory rate limiter
        # In production, use Redis or database-based rate limiting
        
        current_time = time.time()
        window_start = current_time - self.rate_limit_window
        
        # For now, return True (allow all requests)
        # TODO: Implement proper rate limiting with Redis
        return True
    
    def generate_session_token(self, user_id: str) -> str:
        """Generate a session token for user"""
        timestamp = str(int(time.time()))
        data = f"{user_id}:{timestamp}:{self.api_key}"
        return hashlib.sha256(data.encode()).hexdigest()
    
    def validate_session_token(self, token: str, user_id: str) -> bool:
        """Validate a session token"""
        # This is a basic implementation
        # In production, use JWT or similar secure tokens
        expected_token = self.generate_session_token(user_id)
        return token == expected_token
    
    def get_user_permissions(self, user_id: str) -> Dict[str, bool]:
        """Get user permissions (placeholder for future implementation)"""
        # For now, return basic permissions
        # In production, integrate with your user management system
        return {
            "can_use_ai": True,
            "can_stream": True,
            "can_use_langchain": True,
            "rate_limit": self.max_requests_per_window,
            "daily_token_limit": 10000
        }

# Global auth instance
auth_manager = AuthManager() 