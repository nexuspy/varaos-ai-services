#!/usr/bin/env python3
"""
Test script for the streaming automation endpoint
"""

import asyncio
import httpx
import json

BASE_URL = "http://localhost:8000"

async def test_streaming_endpoint():
    """Test the streaming automation endpoint"""
    
    print("🔄 Testing Streaming Automation Endpoint")
    print("=" * 50)
    
    async with httpx.AsyncClient() as client:
        # Step 1: Create a streaming draft request
        print("\n1. Creating streaming draft request...")
        try:
            draft_request = {
                "prompt": "Send a daily email report with sales data from the database",
                "context": {
                    "user_preferences": {
                        "email": "admin@example.com",
                        "timezone": "UTC"
                    }
                },
                "stream": True
            }
            
            response = await client.post(
                f"{BASE_URL}/api/automation/draft",
                json=draft_request,
                headers={"Authorization": "Bearer test-token"}
            )
            
            if response.status_code == 200:
                draft_data = response.json()
                draft_id = draft_data.get("draft_id")
                stream_url = draft_data.get("stream_url")
                print(f"✅ Streaming draft created: {draft_id}")
                print(f"   Stream URL: {stream_url}")
                
                # Step 2: Test the streaming endpoint
                print("\n2. Testing streaming endpoint...")
                try:
                    async with client.stream(
                        "GET",
                        f"{BASE_URL}/api/automation/draft/{draft_id}/stream",
                        headers={"Authorization": "Bearer test-token"}
                    ) as response:
                        
                        if response.status_code == 200:
                            print("✅ Stream connection established")
                            print("   Receiving updates...")
                            
                            update_count = 0
                            async for line in response.aiter_lines():
                                if line.startswith("data: "):
                                    try:
                                        data = json.loads(line[6:])  # Remove "data: " prefix
                                        update_count += 1
                                        update_type = data.get("type", "unknown")
                                        print(f"   Update {update_count}: {update_type}")
                                        
                                        if update_type == "complete":
                                            print("✅ Stream completed successfully")
                                            break
                                        elif update_type == "error":
                                            print(f"❌ Stream error: {data.get('error', 'Unknown error')}")
                                            break
                                            
                                    except json.JSONDecodeError as e:
                                        print(f"   Invalid JSON: {line}")
                                        
                                    # Limit updates for testing
                                    if update_count >= 10:
                                        print("   (Limited to 10 updates for testing)")
                                        break
                            
                            print(f"✅ Streaming test completed ({update_count} updates received)")
                            
                        else:
                            print(f"❌ Stream connection failed: {response.status_code}")
                            
                except Exception as e:
                    print(f"❌ Streaming test error: {e}")
                    
            else:
                print(f"❌ Draft creation failed: {response.status_code}")
                print(f"   Response: {response.text}")
                
        except Exception as e:
            print(f"❌ Draft creation error: {e}")

if __name__ == "__main__":
    print("VaraOS AI Services - Streaming Test")
    print("Make sure the service is running on http://localhost:8000")
    print()
    
    asyncio.run(test_streaming_endpoint())
    
    print("\n" + "=" * 50)
    print("🎉 Streaming Test Complete!")
    print("\nIf you see ✅ marks above, the streaming system is working correctly!")
    print("\nYou can also test manually with:")
    print("curl -N http://localhost:8000/api/automation/draft/{draft_id}/stream")
