from fastapi import APIRouter, Request, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional, Dict, Any
import logging
import json
from datetime import datetime
from shared.auth import auth_manager
from agents.gemini2_5_agent import Gemini25Agent
from langchain_chains.gemini_chain import GeminiLangChainAgent
from fastapi.responses import StreamingResponse
from shared.cache import cache_manager
logger = logging.getLogger(__name__)
router = APIRouter()

# ----------------------------
# Initialize Agents
# ----------------------------

try:
    gemini_agent = Gemini25Agent()
    langchain_agent = GeminiLangChainAgent()
    agents_available = True
except Exception as e:
    logger.error(f"Failed to initialize agents: {e}")
    agents_available = False


# ----------------------------
# Request Models
# ----------------------------

class AgentRequest(BaseModel):
    """Request for Gemini or LangChain model processing"""
    prompt: str
    stream: bool = False
    use_langchain: bool = False
    metadata: Optional[Dict[str, Any]] = None


class ChatRequest(BaseModel):
    """Request for conversational chat"""
    message: str
    context: Optional[Dict[str, Any]] = None


# ----------------------------
# Auth Dependency
# ----------------------------

async def get_auth_context(request: Request) -> Dict[str, Any]:
    """Authenticate and return user context using auth_manager"""
    return auth_manager.validate_request(request)


# ----------------------------
# Status Endpoint
# ----------------------------

@router.get("/")
async def get_agent_status():
    """Check if AI agent service is operational"""
    return {
        "status": "Agent service is running",
        "agents_available": agents_available,
        "models": ["gemini-2.0-flash-exp"] if agents_available else [],
        "features": [
            "gemini_responses",
            "langchain_workflows",
            "conversational_ai",
            "api_key_authentication",
            "stateless_execution"
        ],
        "version": "2.0.0",
    }


# ----------------------------
# Gemini Direct Response
# ----------------------------

@router.post("/gemini")
async def run_gemini_agent(
    request: AgentRequest,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Run the Gemini agent directly for AI text generation"""
    if not agents_available:
        raise HTTPException(status_code=503, detail="AI agents not available")

    try:
        user_id = auth_context.get("user_id")

        logger.info(f"[Gemini] Processing prompt for user {user_id}")

        result = await gemini_agent.generate_response(
            request.prompt,
            stream=request.stream,
        )

        return {
            "status": "success",
            "response": result.get("response"),
            "model": result.get("model", "gemini-2.0-flash-exp"),
            "usage": result.get("usage"),
            "metadata": {
                "timestamp": datetime.utcnow().isoformat(),
                "service": "ai.agent.gemini",
                "version": "2.0.0",
                "user_id": user_id,
            },
        }

    except Exception as e:
        logger.error(f"Error in Gemini agent: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ----------------------------
# LangChain Workflow Response
# ----------------------------

@router.post("/langchain")
async def run_langchain_agent(
    request: AgentRequest,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Run Gemini model through LangChain workflow chain"""
    if not agents_available:
        raise HTTPException(status_code=503, detail="AI agents not available")

    try:
        user_id = auth_context.get("user_id")

        logger.info(f"[LangChain] Executing workflow for user {user_id}")

        result = await langchain_agent.process_message(
            request.prompt,
            user_id=user_id,
        )

        return {
            "status": "success",
            "response": result.get("response"),
            "metadata": {
                "timestamp": datetime.utcnow().isoformat(),
                "service": "ai.agent.langchain",
                "version": "2.0.0",
                "user_id": user_id,
            },
        }

    except Exception as e:
        logger.error(f"Error in LangChain agent: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ----------------------------
# Conversational Chat (Stateless)
# ----------------------------

@router.post("/chat")
async def chat_with_agent(request: ChatRequest, auth_context: Dict[str, Any] = Depends(get_auth_context)):
    """
    Chat endpoint for AI agent with context memory provided by the main app.
    The microservice does NOT persist any DB data.
    """
    if not agents_available:
        raise HTTPException(status_code=503, detail="AI agents unavailable")

    user_id = auth_context.get("user_id", "system")

    try:
        # context is passed directly from main app
        context = request.context or []

        # Optional: temporarily store in Redis for short-term continuity
        session_id = request.conversation_id or f"temp_{user_id}"
        if context:
            cache_manager.redis_client.setex(
                f"memory:{session_id}", 6 * 3600, json.dumps(context)
            )

        # Run AI response
        response = await gemini_agent.chat_response(request.prompt, context=context)

        # Cache the response for continuity (not permanent)
        cache_manager.redis_client.setex(
            f"memory:last_response:{session_id}",
            6 * 3600,
            json.dumps({"response": response["response"]})
        )

        return {
            "status": "success",
            "response": response["response"],
            "metadata": {
                "service": "ai.chat.microservice",
                "timestamp": datetime.utcnow().isoformat()
            }
        }

    except Exception as e:
        logger.error(f"Chat error: {e}")
        raise HTTPException(status_code=500, detail=str(e))



# ----------------------------
# Streaming Gemini Responses (Optional)
# ----------------------------

@router.post("/gemini/stream")
async def stream_gemini_response(
    request: AgentRequest,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Stream Gemini model output as Server-Sent Events (SSE)"""
    if not agents_available:
        raise HTTPException(status_code=503, detail="AI agents not available")

    async def generate():
        try:
            stream = await gemini_agent.generate_response(
                request.prompt, stream=True
            )
            async for chunk in stream:
                yield f"data: {json.dumps(chunk)}\n\n"
        except Exception as e:
            logger.error(f"Error streaming Gemini output: {e}")
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


# ----------------------------
# Publish Signal (Integration)
# ----------------------------

@router.post("/publish")
async def publish_agent_event(
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Signal endpoint for confirming AI agent availability"""
    user_id = auth_context.get("user_id", "system")
    return {
        "status": "success",
        "message": "Agent publish signal received.",
        "metadata": {
            "timestamp": datetime.utcnow().isoformat(),
            "service": "ai.agent.service",
            "version": "2.0.0",
            "user_id": user_id,
        },
    }
