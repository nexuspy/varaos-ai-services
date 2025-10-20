#!/usr/bin/env python3
"""
Upstash Redis Setup Script for VaraOS AI Services
This script helps you configure and test Upstash Redis connection.
"""

import os
import sys
from pathlib import Path

def print_banner():
    """Print setup banner"""
    print("=" * 60)
    print("🚀 Upstash Redis Setup for VaraOS AI Services")
    print("=" * 60)
    print("Upstash Redis is perfect for serverless environments!")
    print("Free tier includes: 10,000 requests/day, 256MB storage")
    print("=" * 60)

def check_env_file():
    """Check if .env file exists"""
    env_file = Path(".env")
    if not env_file.exists():
        print("❌ No .env file found!")
        print("📝 Creating .env file from template...")
        
        # Copy from env.example if it exists
        example_file = Path("env.example")
        if example_file.exists():
            with open(example_file, 'r') as f:
                content = f.read()
            
            with open(env_file, 'w') as f:
                f.write(content)
            
            print("✅ Created .env file from template")
            print("📝 Please edit .env file with your Upstash Redis credentials")
        else:
            print("❌ env.example file not found")
            return False
        
        return False
    
    print("✅ .env file found")
    return True

def get_upstash_credentials():
    """Get Upstash Redis credentials from user"""
    print("\n🔑 Upstash Redis Configuration")
    print("Choose configuration method:")
    print("1. UPSTASH_REDIS_URL (recommended)")
    print("2. Individual credentials (UPSTASH_REDIS_HOST + UPSTASH_REDIS_TOKEN)")
    
    choice = input("\nEnter your choice (1 or 2): ").strip()
    
    if choice == "1":
        print("\n📝 Enter your UPSTASH_REDIS_URL:")
        print("Format: redis://username:password@host:port")
        print("You can find this in your Upstash dashboard")
        
        redis_url = input("UPSTASH_REDIS_URL: ").strip()
        if redis_url:
            return {"UPSTASH_REDIS_URL": redis_url}
    
    elif choice == "2":
        print("\n📝 Enter your individual Upstash Redis credentials:")
        
        host = input("UPSTASH_REDIS_HOST (e.g., host.upstash.io): ").strip()
        token = input("UPSTASH_REDIS_TOKEN: ").strip()
        
        if host and token:
            return {
                "UPSTASH_REDIS_HOST": host,
                "UPSTASH_REDIS_TOKEN": token
            }
    
    print("❌ Invalid choice or missing credentials")
    return None

def update_env_file(credentials):
    """Update .env file with Upstash Redis credentials"""
    env_file = Path(".env")
    
    if not env_file.exists():
        print("❌ .env file not found")
        return False
    
    # Read current content
    with open(env_file, 'r') as f:
        lines = f.readlines()
    
    # Update or add credentials
    updated = False
    for key, value in credentials.items():
        found = False
        for i, line in enumerate(lines):
            if line.startswith(f"{key}="):
                lines[i] = f"{key}={value}\n"
                found = True
                updated = True
                break
        
        if not found:
            lines.append(f"{key}={value}\n")
            updated = True
    
    # Write updated content
    if updated:
        with open(env_file, 'w') as f:
            f.writelines(lines)
        print("✅ Updated .env file with Upstash Redis credentials")
        return True
    
    return False

def test_connection():
    """Test Upstash Redis connection"""
    print("\n🧪 Testing Upstash Redis connection...")
    
    try:
        # Load environment variables
        from dotenv import load_dotenv
        load_dotenv()
        
        # Test cache manager
        from shared.cache import cache_manager
        
        status = cache_manager.get_cache_status()
        print(f"Cache Status: {status}")
        
        if status.get("upstash_enabled"):
            print("✅ Upstash Redis connection successful!")
            return True
        elif status.get("redis_connected"):
            print("⚠️  Redis connected but not Upstash (check SSL configuration)")
            return False
        else:
            print("❌ Redis connection failed")
            return False
            
    except Exception as e:
        print(f"❌ Error testing connection: {e}")
        return False

def show_next_steps():
    """Show next steps for the user"""
    print("\n🎯 Next Steps:")
    print("1. ✅ Upstash Redis is now configured")
    print("2. 🚀 Start your application: python start_app.py")
    print("3. 📊 Check cache status: http://localhost:8000/cache/status")
    print("4. ⚙️  Check Redis config: http://localhost:8000/redis/config")
    print("5. 📚 View API docs: http://localhost:8000/docs")
    
    print("\n💡 Benefits of Upstash Redis:")
    print("   • Serverless-friendly (no connection management)")
    print("   • Global edge locations for low latency")
    print("   • Automatic scaling")
    print("   • Free tier: 10,000 requests/day, 256MB storage")
    print("   • Built-in SSL/TLS encryption")

def main():
    """Main setup function"""
    print_banner()
    
    # Check environment file
    if not check_env_file():
        print("\n📝 Please create a .env file first")
        return
    
    # Get credentials
    credentials = get_upstash_credentials()
    if not credentials:
        print("\n❌ Setup cancelled - no credentials provided")
        return
    
    # Update .env file
    if not update_env_file(credentials):
        print("\n❌ Failed to update .env file")
        return
    
    # Test connection
    if test_connection():
        show_next_steps()
    else:
        print("\n❌ Connection test failed")
        print("Please check your credentials and try again")

if __name__ == "__main__":
    main() 