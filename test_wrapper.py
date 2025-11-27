import requests
import json
import os
from dotenv import load_dotenv

load_dotenv()

API_URL = "http://localhost:8000/api/wrapper/process"
API_KEY = os.getenv("MICROSERVICE_API_KEY", "test_key")

def test_wrapper(prompt):
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }
    data = {
        "prompt": prompt,
        "context": {"user_id": "test_user"}
    }
    
    print(f"\nTesting prompt: '{prompt}'")
    try:
        response = requests.post(API_URL, headers=headers, json=data)
        if response.status_code == 200:
            print("Response:", json.dumps(response.json(), indent=2))
        else:
            print(f"Error {response.status_code}: {response.text}")
    except Exception as e:
        print(f"Request failed: {e}")

if __name__ == "__main__":
    test_wrapper("Create a workflow to scrape Google search results")
    test_wrapper("What is the capital of France?")
    test_wrapper("Send an email to john@example.com")
