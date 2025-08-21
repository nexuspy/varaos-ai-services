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

# Global config instance
config = Config() 