#!/usr/bin/env python3
"""
Comprehensive test script for streaming automation endpoint
"""

import asyncio
import httpx
import json
import time

BASE_URL = "http://localhost:8000"

async def test_streaming_complete_flow():
    """Test the complete streaming flow"""
    
    print("🔄 Testing Complete Streaming Flow")
    print("=" * 50)
    
    async with httpx.AsyncClient(timeout=30.0) as client:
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
                
                # Step 2: Check debug endpoint
                print("\n2. Checking debug endpoint...")
                try:
                    debug_response = await client.get(
                        f"{BASE_URL}/api/automation/debug/streaming-requests",
                        headers={"Authorization": "Bearer test-token"}
                    )
                    
                    if debug_response.status_code == 200:
                        debug_data = debug_response.json()
                        print(f"✅ Debug info retrieved")
                        print(f"   Total streaming requests: {debug_data.get('total_requests', 0)}")
                        
                        if draft_id in debug_data.get('streaming_requests', {}):
                            print(f"   ✅ Our draft {draft_id} is in the streaming requests")
                        else:
                            print(f"   ❌ Our draft {draft_id} is NOT in the streaming requests")
                            print(f"   Available drafts: {list(debug_data.get('streaming_requests', {}).keys())}")
                    else:
                        print(f"❌ Debug endpoint failed: {debug_response.status_code}")
                        
                except Exception as e:
                    print(f"❌ Debug endpoint error: {e}")
                
                # Step 3: Test the streaming endpoint immediately
                print("\n3. Testing streaming endpoint immediately...")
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
                                        message = data.get("message", "")
                                        
                                        print(f"   Update {update_count}: {update_type}")
                                        if message:
                                            print(f"      Message: {message}")
                                        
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
                            
                except Exception as e:
                    print(f"❌ Streaming test error: {e}")
                
                # Step 4: Test with a small delay
                print("\n4. Testing with a small delay...")
                await asyncio.sleep(1)
                
                try:
                    async with client.stream(
                        "GET",
                        f"{BASE_URL}/api/automation/draft/{draft_id}/stream",
                        headers={"Authorization": "Bearer test-token"}
                    ) as response:
                        
                        if response.status_code == 200:
                            print("✅ Second stream connection established")
                            
                            update_count = 0
                            async for line in response.aiter_lines():
                                if line.startswith("data: "):
                                    try:
                                        data = json.loads(line[6:])
                                        update_count += 1
                                        update_type = data.get("type", "unknown")
                                        
                                        print(f"   Update {update_count}: {update_type}")
                                        
                                        if update_type in ["complete", "error"]:
                                            break
                                            
                                    except json.JSONDecodeError:
                                        pass
                                        
                                    if update_count >= 5:
                                        break
                            
                            print(f"✅ Second streaming test completed ({update_count} updates)")
                            
                        else:
                            print(f"❌ Second stream connection failed: {response.status_code}")
                            
                except Exception as e:
                    print(f"❌ Second streaming test error: {e}")
                    
            else:
                print(f"❌ Draft creation failed: {response.status_code}")
                print(f"   Response: {response.text}")
                
        except Exception as e:
            print(f"❌ Draft creation error: {e}")

async def test_existing_draft():
    """Test streaming with an existing draft ID"""
    
    print("\n🔄 Testing with Existing Draft ID")
    print("=" * 50)
    
    # Use the draft ID from your error message
    existing_draft_id = "dad73ab8-ef29-4041-b318-aaf621ceaf49"
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            async with client.stream(
                "GET",
                f"{BASE_URL}/api/automation/draft/{existing_draft_id}/stream",
                headers={"Authorization": "Bearer test-token"}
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
                                
                                print(f"   Update {update_count}: {update_type}")
                                if message:
                                    print(f"      Message: {message}")
                                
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
                    
        except Exception as e:
            print(f"❌ Existing draft streaming test error: {e}")

if __name__ == "__main__":
    print("VaraOS AI Services - Comprehensive Streaming Test")
    print("Make sure the service is running on http://localhost:8000")
    print()
    
    async def main():
        await test_streaming_complete_flow()
        await test_existing_draft()
        
        print("\n" + "=" * 50)
        print("🎉 Comprehensive Streaming Test Complete!")
        print("\nIf you see ✅ marks above, the streaming system is working correctly!")
        print("\nThe fallback mechanism should handle missing streaming requests gracefully.")
    
    asyncio.run(main())
