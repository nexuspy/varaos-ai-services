#!/usr/bin/env python3
"""
Test script using the test endpoints (no auth required)
"""

import asyncio
import httpx
import json

BASE_URL = "http://localhost:8000"

async def test_streaming_with_test_endpoints():
    """Test streaming using the test endpoints"""
    
    print("🔄 Testing Streaming with Test Endpoints (No Auth)")
    print("=" * 60)
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        # Step 1: Create a streaming draft request using test endpoint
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
                f"{BASE_URL}/api/automation/test/draft",
                json=draft_request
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
                        f"{BASE_URL}/api/automation/test/draft/{draft_id}/stream"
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
                                        message = data.get("message", "")
                                        phase = data.get("phase", "")
                                        
                                        print(f"   Update {update_count}: {update_type}")
                                        if message:
                                            print(f"      Message: {message}")
                                        if phase:
                                            print(f"      Phase: {phase}")
                                        
                                        if update_type == "complete":
                                            print("✅ Stream completed successfully")
                                            break
                                        elif update_type == "error":
                                            print(f"❌ Stream error: {data.get('error', 'Unknown error')}")
                                            break
                                            
                                    except json.JSONDecodeError as e:
                                        print(f"   Invalid JSON: {line}")
                                        
                                    # Limit updates for testing
                                    if update_count >= 15:
                                        print("   (Limited to 15 updates for testing)")
                                        break
                            
                            print(f"✅ Streaming test completed ({update_count} updates received)")
                            
                        else:
                            print(f"❌ Stream connection failed: {response.status_code}")
                            print(f"   Response: {response.text}")
                            
                except Exception as e:
                    print(f"❌ Streaming test error: {e}")
                    
            else:
                print(f"❌ Draft creation failed: {response.status_code}")
                print(f"   Response: {response.text}")
                
        except Exception as e:
            print(f"❌ Draft creation error: {e}")

async def test_existing_draft_with_test_endpoint():
    """Test streaming with existing draft ID using test endpoint"""
    
    print("\n🔄 Testing Existing Draft with Test Endpoint")
    print("=" * 60)
    
    # Use the draft ID from your error message
    existing_draft_id = "dad73ab8-ef29-4041-b318-aaf621ceaf49"
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            async with client.stream(
                "GET",
                f"{BASE_URL}/api/automation/test/draft/{existing_draft_id}/stream"
            ) as response:
                
                if response.status_code == 200:
                    print("✅ Stream connection established for existing draft")
                    
                    update_count = 0
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            try:
                                data = json.loads(line[6:])
                                update_count += 1
                                update_type = data.get("type", "unknown")
                                message = data.get("message", "")
                                phase = data.get("phase", "")
                                
                                print(f"   Update {update_count}: {update_type}")
                                if message:
                                    print(f"      Message: {message}")
                                if phase:
                                    print(f"      Phase: {phase}")
                                
                                if update_type == "complete":
                                    print("✅ Stream completed successfully")
                                    break
                                elif update_type == "error":
                                    print(f"❌ Stream error: {data.get('error', 'Unknown error')}")
                                    break
                                    
                            except json.JSONDecodeError as e:
                                print(f"   Invalid JSON: {line}")
                                
                            if update_count >= 10:
                                print("   (Limited to 10 updates for testing)")
                                break
                    
                    print(f"✅ Existing draft streaming test completed ({update_count} updates)")
                    
                else:
                    print(f"❌ Stream connection failed: {response.status_code}")
                    print(f"   Response: {response.text}")
                    
        except Exception as e:
            print(f"❌ Existing draft streaming test error: {e}")

if __name__ == "__main__":
    print("VaraOS AI Services - Test Endpoint Streaming Test")
    print("Make sure the service is running on http://localhost:8000")
    print()
    
    async def main():
        await test_streaming_with_test_endpoints()
        await test_existing_draft_with_test_endpoint()
        
        print("\n" + "=" * 60)
        print("🎉 Test Endpoint Streaming Test Complete!")
        print("\nIf you see ✅ marks above, the streaming system is working correctly!")
        print("\nThe fallback mechanism should handle missing streaming requests gracefully.")
        print("If you see 'Creating fallback automation...' messages, that means the")
        print("streaming request was not found, but the system handled it gracefully.")
    
    asyncio.run(main())
