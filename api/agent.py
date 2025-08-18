from fastapi import APIRouter, Request, HTTPException
import os

router = APIRouter()

@router.post("/")
async def run_agent(request: Request):
    # API key validation (simple version)
    api_key = request.headers.get("x-api-key")
    if api_key != os.getenv("MICROSERVICE_API_KEY"):
        raise HTTPException(status_code=401, detail="Unauthorized")
    body = await request.json()
    # Agent logic here (call LLM, LangChain, etc.)
    result = {"message": "Hello, agent is working!"}
    return result
