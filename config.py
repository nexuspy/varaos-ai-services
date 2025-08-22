import os
from typing import Optional
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Config:
    """Configuration class for AI services"""
    
    # API Configuration
    MICROSERVICE_API_KEY: Optional[str] = os.getenv("MICROSERVICE_API_KEY")
    
    # AI Service API Keys
    GOOGLE_API_KEY: Optional[str] = os.getenv("GOOGLE_API_KEY")
    OPENAI_API_KEY: Optional[str] = os.getenv("OPENAI_API_KEY")
    ANTHROPIC_API_KEY: Optional[str] = os.getenv("ANTHROPIC_API_KEY")
    
    # Upstash Redis Configuration (recommended for serverless)
    UPSTASH_REDIS_URL: Optional[str] = os.getenv("UPSTASH_REDIS_URL")
    UPSTASH_REDIS_HOST: Optional[str] = os.getenv("UPSTASH_REDIS_HOST")
    UPSTASH_REDIS_PORT: Optional[int] = int(os.getenv("UPSTASH_REDIS_PORT", "6379"))
    UPSTASH_REDIS_TOKEN: Optional[str] = os.getenv("UPSTASH_REDIS_TOKEN")
    
    # Local Redis Configuration (fallback for development)
    REDIS_HOST: Optional[str] = os.getenv("REDIS_HOST")
    REDIS_PORT: Optional[int] = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_DB: Optional[int] = int(os.getenv("REDIS_DB", "0"))
    REDIS_PASSWORD: Optional[str] = os.getenv("REDIS_PASSWORD")
    
    # Service Configuration
    DEBUG: bool = os.getenv("DEBUG", "False").lower() == "true"
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    
    @classmethod
    def validate(cls) -> list[str]:
        """Validate required configuration and return list of missing keys"""
        missing = []
        
        if not cls.MICROSERVICE_API_KEY:
            missing.append("MICROSERVICE_API_KEY")
        
        return missing
    
    @classmethod
    def get_missing_config_message(cls) -> str:
        """Get a user-friendly message about missing configuration"""
        missing = cls.validate()
        if missing:
            return f"Missing required environment variables: {', '.join(missing)}. Please check your .env file."
        return "Configuration is valid."
    
    @classmethod
    def get_redis_info(cls) -> dict:
        """Get Redis configuration information"""
        return {
            "upstash_redis_url": bool(cls.UPSTASH_REDIS_URL),
            "upstash_redis_host": bool(cls.UPSTASH_REDIS_HOST),
            "upstash_redis_token": bool(cls.UPSTASH_REDIS_TOKEN),
            "local_redis_host": bool(cls.REDIS_HOST),
            "redis_configured": bool(cls.UPSTASH_REDIS_URL or (cls.UPSTASH_REDIS_HOST and cls.UPSTASH_REDIS_TOKEN) or cls.REDIS_HOST)
        }

# Global config instance
config = Config() 