#!/usr/bin/env python3
"""
Simple startup script for VaraOS AI Services
This script helps test the application startup and provides helpful information.
"""

import os
import sys
from pathlib import Path

def check_environment():
    """Check environment configuration"""
    print("🔍 Checking environment configuration...")
    
    # Check if .env file exists
    env_file = Path(".env")
    if not env_file.exists():
        print("⚠️  No .env file found. Creating one from template...")
        print("   Please edit .env file with your API keys")
        print("   See env.example for required configuration")
        return False
    
    # Load environment variables
    from dotenv import load_dotenv
    load_dotenv()
    
    # Check required configuration
    required_keys = ["MICROSERVICE_API_KEY"]
    missing_keys = []
    
    for key in required_keys:
        if not os.getenv(key):
            missing_keys.append(key)
    
    if missing_keys:
        print(f"❌ Missing required environment variables: {', '.join(missing_keys)}")
        print("   Please check your .env file")
        return False
    
    print("✅ Environment configuration looks good!")
    return True

def check_dependencies():
    """Check if all required dependencies are installed"""
    print("🔍 Checking dependencies...")
    
    try:
        import fastapi
        import uvicorn
        import langchain
        import langchain_google_genai
        import redis
        print("✅ All required dependencies are installed")
        return True
    except ImportError as e:
        print(f"❌ Missing dependency: {e}")
        print("   Run: pip install -r requirements.txt")
        return False

def start_application():
    """Start the FastAPI application"""
    print("🚀 Starting VaraOS AI Services...")
    
    try:
        # Import and start the application
        import uvicorn
        from main import app
        
        print("✅ Application imported successfully")
        print("🌐 Starting server on http://localhost:8000")
        print("📊 Health check: http://localhost:8000/health")
        print("⚙️  Config status: http://localhost:8000/config/status")
        print("💾 Cache status: http://localhost:8000/cache/status")
        print("📚 API docs: http://localhost:8000/docs")
        print("\nPress Ctrl+C to stop the server")
        
        uvicorn.run(
            "main:app",
            host="0.0.0.0",
            port=8000,
            reload=True,
            log_level="info"
        )
        
    except Exception as e:
        print(f"❌ Failed to start application: {e}")
        return False

def main():
    """Main function"""
    print("=" * 50)
    print("🚀 VaraOS AI Services Startup")
    print("=" * 50)
    
    # Check dependencies
    if not check_dependencies():
        sys.exit(1)
    
    # Check environment
    if not check_environment():
        print("\n💡 To continue without full configuration:")
        print("   1. Create a .env file with at least MICROSERVICE_API_KEY")
        print("   2. Or set environment variables directly")
        print("   3. Some features may not work without proper configuration")
        
        response = input("\nContinue anyway? (y/N): ").strip().lower()
        if response != 'y':
            sys.exit(1)
    
    # Start application
    start_application()

if __name__ == "__main__":
    main() 