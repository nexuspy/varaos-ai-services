#!/usr/bin/env python3
"""
Simple test script for VaraOS AI Services
Run this to verify the service is working correctly
"""

import asyncio
import sys
import os

# Add the current directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

async def test_config():
    """Test configuration loading"""
    print("🔧 Testing configuration...")
    try:
        from config import config
        missing = config.validate()
        if missing:
            print(f"❌ Missing configuration: {missing}")
            print("   Please create a .env file with required variables")
            return False
        else:
            print("✅ Configuration is valid")
            return True
    except Exception as e:
        print(f"❌ Configuration error: {e}")
        return False

async def test_agents():
    """Test AI agents initialization"""
    print("\n🤖 Testing AI agents...")
    try:
        from agents.gemini2_5_agent import Gemini25Agent
        from langchain_chains.gemini_chain import GeminiLangChainAgent
        
        # Test Gemini agent
        gemini_agent = Gemini25Agent()
        print("✅ Gemini agent initialized")
        
        # Test LangChain agent
        langchain_agent = GeminiLangChainAgent()
        print("✅ LangChain agent initialized")
        
        return True
    except Exception as e:
        print(f"❌ Agent initialization error: {e}")
        print("   This is expected if GOOGLE_API_KEY is not set")
        return False

async def test_cache():
    """Test caching system"""
    print("\n💾 Testing cache system...")
    try:
        from shared.cache import cache_manager
        
        # Test basic cache operations
        test_key = "test_key"
        test_data = {"test": "data"}
        
        # Set cache
        success = cache_manager.cache_conversation("test_user", test_key, test_data)
        if success:
            print("✅ Cache write successful")
        else:
            print("⚠️  Cache write failed (Redis may not be running)")
        
        # Get cache
        cached_data = cache_manager.get_conversation("test_user", test_key)
        if cached_data:
            print("✅ Cache read successful")
        else:
            print("⚠️  Cache read failed (Redis may not be running)")
        
        return True
    except Exception as e:
        print(f"❌ Cache error: {e}")
        return False

async def test_auth():
    """Test authentication system"""
    print("\n🔐 Testing authentication...")
    try:
        from shared.auth import auth_manager
        
        # Test API key validation
        test_key = "test_key"
        is_valid = auth_manager.validate_api_key(test_key)
        print(f"✅ Authentication system working (test key valid: {is_valid})")
        
        return True
    except Exception as e:
        print(f"❌ Authentication error: {e}")
        return False

async def test_automation():
    """Test automation system"""
    print("\n⚙️  Testing automation system...")
    try:
        from automations.agent_runner import automation_runner
        
        print(f"✅ Automation runner initialized")
        print(f"   Agents available: {automation_runner.agents_available}")
        print(f"   Running: {automation_runner.running}")
        
        return True
    except Exception as e:
        print(f"❌ Automation error: {e}")
        return False

async def main():
    """Run all tests"""
    print("🚀 VaraOS AI Services - System Test")
    print("=" * 50)
    
    tests = [
        test_config(),
        test_agents(),
        test_cache(),
        test_auth(),
        test_automation()
    ]
    
    results = await asyncio.gather(*tests, return_exceptions=True)
    
    print("\n" + "=" * 50)
    print("📊 Test Results Summary:")
    
    passed = 0
    total = len(results)
    
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            print(f"❌ Test {i+1} failed with exception: {result}")
        elif result:
            passed += 1
            print(f"✅ Test {i+1} passed")
        else:
            print(f"❌ Test {i+1} failed")
    
    print(f"\n🎯 Overall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! Your AI service is ready to run.")
        print("\nTo start the service, run:")
        print("  uvicorn main:app --reload")
        print("\nThen visit: http://localhost:8000/docs")
    else:
        print("⚠️  Some tests failed. Check the configuration and dependencies.")
        print("\nMake sure you have:")
        print("  1. Created a .env file with required API keys")
        print("  2. Installed all dependencies: pip install -r requirements.txt")
        print("  3. Set up Redis (optional, for caching)")

if __name__ == "__main__":
    asyncio.run(main()) 