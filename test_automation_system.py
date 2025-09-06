#!/usr/bin/env python3
"""
Test script for the VaraOS AI Services Automation System
"""

import asyncio
import json
import httpx
from datetime import datetime

BASE_URL = "http://localhost:8000"

async def test_automation_system():
    """Test the complete automation system"""
    
    print("🚀 Testing VaraOS AI Services Automation System")
    print("=" * 50)
    
    async with httpx.AsyncClient() as client:
        # Test 1: Health Check
        print("\n1. Testing Health Check...")
        try:
            response = await client.get(f"{BASE_URL}/health")
            print(f"✅ Health Check: {response.status_code}")
            print(f"   Response: {response.json()}")
        except Exception as e:
            print(f"❌ Health Check Failed: {e}")
            return
        
        # Test 2: Automation Service Status
        print("\n2. Testing Automation Service Status...")
        try:
            response = await client.get(f"{BASE_URL}/api/automation/")
            print(f"✅ Automation Status: {response.status_code}")
            status = response.json()
            print(f"   Builder Available: {status.get('builder_available', False)}")
            print(f"   Active Drafts: {status.get('active_drafts', 0)}")
            print(f"   Active Automations: {status.get('active_automations', 0)}")
        except Exception as e:
            print(f"❌ Automation Status Failed: {e}")
            return
        
        # Test 3: Create Automation Draft
        print("\n3. Testing Automation Draft Creation...")
        try:
            draft_request = {
                "prompt": "Send a daily email report with system status",
                "context": {
                    "user_preferences": {
                        "email": "admin@example.com",
                        "timezone": "UTC"
                    }
                },
                "stream": False
            }
            
            response = await client.post(
                f"{BASE_URL}/api/automation/draft",
                json=draft_request,
                headers={"Authorization": "Bearer test-token"}  # Mock auth
            )
            
            if response.status_code == 200:
                draft_data = response.json()
                draft_id = draft_data.get("draft_id")
                print(f"✅ Draft Created: {draft_id}")
                print(f"   Status: {draft_data.get('status')}")
                
                # Test 4: Get Draft Details
                print("\n4. Testing Draft Retrieval...")
                try:
                    response = await client.get(
                        f"{BASE_URL}/api/automation/draft/{draft_id}",
                        headers={"Authorization": "Bearer test-token"}
                    )
                    
                    if response.status_code == 200:
                        draft_details = response.json()
                        print(f"✅ Draft Retrieved: {draft_id}")
                        print(f"   Status: {draft_details.get('draft', {}).get('status')}")
                        
                        # Test 5: Refine Draft
                        print("\n5. Testing Draft Refinement...")
                        try:
                            refine_request = {
                                "feedback": "Make it run every Monday instead of daily, and include more detailed metrics",
                                "context": {}
                            }
                            
                            response = await client.post(
                                f"{BASE_URL}/api/automation/draft/{draft_id}/refine",
                                json=refine_request,
                                headers={"Authorization": "Bearer test-token"}
                            )
                            
                            if response.status_code == 200:
                                refine_data = response.json()
                                print(f"✅ Draft Refined: {draft_id}")
                                print(f"   Status: {refine_data.get('status')}")
                                
                                # Test 6: Finalize Automation
                                print("\n6. Testing Automation Finalization...")
                                try:
                                    finalize_request = {
                                        "draft_id": draft_id,
                                        "name": "Weekly System Report",
                                        "description": "Automated weekly system status report"
                                    }
                                    
                                    response = await client.post(
                                        f"{BASE_URL}/api/automation/finalize",
                                        json=finalize_request,
                                        headers={"Authorization": "Bearer test-token"}
                                    )
                                    
                                    if response.status_code == 200:
                                        finalize_data = response.json()
                                        automation_id = finalize_data.get("automation_id")
                                        print(f"✅ Automation Finalized: {automation_id}")
                                        print(f"   Status: {finalize_data.get('status')}")
                                        
                                        # Test 7: Run Automation
                                        print("\n7. Testing Automation Execution...")
                                        try:
                                            run_request = {
                                                "automation_id": automation_id,
                                                "context": {
                                                    "variables": {
                                                        "report_period": "last_week"
                                                    }
                                                },
                                                "priority": 0
                                            }
                                            
                                            response = await client.post(
                                                f"{BASE_URL}/api/automation/run",
                                                json=run_request,
                                                headers={"Authorization": "Bearer test-token"}
                                            )
                                            
                                            if response.status_code == 200:
                                                run_data = response.json()
                                                execution_id = run_data.get("execution_id")
                                                print(f"✅ Automation Started: {execution_id}")
                                                print(f"   Status: {run_data.get('status')}")
                                                
                                                # Test 8: Check Execution Status
                                                print("\n8. Testing Execution Status...")
                                                await asyncio.sleep(2)  # Wait a bit
                                                
                                                try:
                                                    response = await client.get(
                                                        f"{BASE_URL}/api/automation/execution/{execution_id}",
                                                        headers={"Authorization": "Bearer test-token"}
                                                    )
                                                    
                                                    if response.status_code == 200:
                                                        exec_data = response.json()
                                                        print(f"✅ Execution Status Retrieved")
                                                        print(f"   Status: {exec_data.get('execution', {}).get('status')}")
                                                        print(f"   Results: {len(exec_data.get('execution', {}).get('results', []))}")
                                                    else:
                                                        print(f"❌ Execution Status Failed: {response.status_code}")
                                                except Exception as e:
                                                    print(f"❌ Execution Status Error: {e}")
                                                
                                            else:
                                                print(f"❌ Automation Run Failed: {response.status_code}")
                                        except Exception as e:
                                            print(f"❌ Automation Run Error: {e}")
                                    
                                    else:
                                        print(f"❌ Finalization Failed: {response.status_code}")
                                except Exception as e:
                                    print(f"❌ Finalization Error: {e}")
                            
                            else:
                                print(f"❌ Refinement Failed: {response.status_code}")
                        except Exception as e:
                            print(f"❌ Refinement Error: {e}")
                    
                    else:
                        print(f"❌ Draft Retrieval Failed: {response.status_code}")
                except Exception as e:
                    print(f"❌ Draft Retrieval Error: {e}")
            
            else:
                print(f"❌ Draft Creation Failed: {response.status_code}")
                print(f"   Response: {response.text}")
        except Exception as e:
            print(f"❌ Draft Creation Error: {e}")
        
        # Test 9: List Automations
        print("\n9. Testing Automation Listing...")
        try:
            response = await client.get(
                f"{BASE_URL}/api/automation/automations",
                headers={"Authorization": "Bearer test-token"}
            )
            
            if response.status_code == 200:
                automations_data = response.json()
                print(f"✅ Automations Listed")
                print(f"   Total: {automations_data.get('total', 0)}")
                print(f"   Status: {automations_data.get('status')}")
            else:
                print(f"❌ Automation Listing Failed: {response.status_code}")
        except Exception as e:
            print(f"❌ Automation Listing Error: {e}")
        
        # Test 10: Scheduler Status
        print("\n10. Testing Scheduler Status...")
        try:
            response = await client.get(
                f"{BASE_URL}/api/automation/scheduler/status",
                headers={"Authorization": "Bearer test-token"}
            )
            
            if response.status_code == 200:
                scheduler_data = response.json()
                print(f"✅ Scheduler Status Retrieved")
                print(f"   Running: {scheduler_data.get('scheduler_running', False)}")
                print(f"   Scheduled: {scheduler_data.get('scheduled_automations', {}).get('total_scheduled', 0)}")
            else:
                print(f"❌ Scheduler Status Failed: {response.status_code}")
        except Exception as e:
            print(f"❌ Scheduler Status Error: {e}")
    
    print("\n" + "=" * 50)
    print("🎉 Automation System Test Complete!")
    print("\nTo run the service:")
    print("  uvicorn main:app --reload --host 0.0.0.0 --port 8000")
    print("\nTo test streaming:")
    print("  curl -N http://localhost:8000/api/automation/draft/{draft_id}/stream")

async def test_streaming():
    """Test streaming functionality"""
    print("\n🔄 Testing Streaming Functionality...")
    
    async with httpx.AsyncClient() as client:
        try:
            # Create a streaming draft
            draft_request = {
                "prompt": "Create a simple automation that logs system status",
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
                
                print(f"✅ Streaming Draft Created: {draft_id}")
                print(f"   Stream URL: {stream_url}")
                
                # Test streaming (simplified)
                print("   Note: Full streaming test requires EventSource client")
                
        except Exception as e:
            print(f"❌ Streaming Test Error: {e}")

if __name__ == "__main__":
    print("VaraOS AI Services - Automation System Test")
    print("Make sure the service is running on http://localhost:8000")
    print()
    
    # Run the main test
    asyncio.run(test_automation_system())
    
    # Run streaming test
    asyncio.run(test_streaming())
