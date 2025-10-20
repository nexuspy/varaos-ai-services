#!/usr/bin/env python3
"""
Quick test script to verify the automation API endpoint works
"""

import asyncio
import httpx
import json

BASE_URL = "http://localhost:8000"

async def test_automation_endpoint():
    """Test the automation draft creation endpoint"""
    
    print("🧪 Testing Automation API Endpoint")
    print("=" * 40)
    
    async with httpx.AsyncClient() as client:
        # Test 1: Health Check
        print("\n1. Testing Health Check...")
        try:
            response = await client.get(f"{BASE_URL}/health")
            if response.status_code == 200:
                print("✅ Health Check: OK")
            else:
                print(f"❌ Health Check Failed: {response.status_code}")
                return
        except Exception as e:
            print(f"❌ Health Check Error: {e}")
            print("Make sure the service is running: uvicorn main:app --reload")
            return
        
        # Test 2: Automation Service Status
        print("\n2. Testing Automation Service Status...")
        try:
            response = await client.get(f"{BASE_URL}/api/automation/")
            if response.status_code == 200:
                status = response.json()
                print("✅ Automation Service: OK")
                print(f"   Builder Available: {status.get('builder_available', False)}")
                print(f"   Active Drafts: {status.get('active_drafts', 0)}")
            else:
                print(f"❌ Automation Service Failed: {response.status_code}")
                return
        except Exception as e:
            print(f"❌ Automation Service Error: {e}")
            return
        
        # Test 3: Create Automation Draft
        print("\n3. Testing Automation Draft Creation...")
        try:
            draft_request = {
                "prompt": "Send a daily email report with sales data from the database",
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
                print(f"✅ Draft Created Successfully!")
                print(f"   Draft ID: {draft_id}")
                print(f"   Status: {draft_data.get('status')}")
                
                if draft_data.get('automation_spec'):
                    spec = draft_data['automation_spec']
                    print(f"   Automation Name: {spec.get('name', 'N/A')}")
                    print(f"   Trigger Type: {spec.get('trigger_type', 'N/A')}")
                    print(f"   Actions: {len(spec.get('actions', []))}")
                
                if draft_data.get('validation'):
                    validation = draft_data['validation']
                    print(f"   Validation: {'✅ Valid' if validation.get('valid') else '❌ Invalid'}")
                    if validation.get('errors'):
                        print(f"   Errors: {validation['errors']}")
                
                return draft_id
                
            else:
                print(f"❌ Draft Creation Failed: {response.status_code}")
                print(f"   Response: {response.text}")
                return None
                
        except Exception as e:
            print(f"❌ Draft Creation Error: {e}")
            return None

async def test_draft_retrieval(draft_id):
    """Test retrieving the created draft"""
    if not draft_id:
        return
    
    print(f"\n4. Testing Draft Retrieval...")
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(
                f"{BASE_URL}/api/automation/draft/{draft_id}",
                headers={"Authorization": "Bearer test-token"}
            )
            
            if response.status_code == 200:
                draft_data = response.json()
                print("✅ Draft Retrieved Successfully!")
                print(f"   Status: {draft_data.get('draft', {}).get('status')}")
                
                if draft_data.get('preview'):
                    preview = draft_data['preview']
                    print(f"   Preview: {preview.get('name', 'N/A')}")
                    print(f"   Trigger Summary: {preview.get('trigger_summary', 'N/A')}")
            else:
                print(f"❌ Draft Retrieval Failed: {response.status_code}")
                
        except Exception as e:
            print(f"❌ Draft Retrieval Error: {e}")

if __name__ == "__main__":
    print("VaraOS AI Services - Automation API Test")
    print("Make sure the service is running on http://localhost:8000")
    print()
    
    async def main():
        draft_id = await test_automation_endpoint()
        await test_draft_retrieval(draft_id)
        
        print("\n" + "=" * 40)
        print("🎉 Test Complete!")
        print("\nIf you see ✅ marks above, the automation system is working correctly!")
        print("\nNext steps:")
        print("1. Try refining the draft with feedback")
        print("2. Finalize the automation")
        print("3. Run the automation")
        print("4. Check execution status and logs")
    
    asyncio.run(main())
