from fastapi import APIRouter, HTTPException, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional, Dict, Any
import json
import logging
import asyncio
from datetime import datetime
from shared.auth import auth_manager
from agents.gemini2_5_agent import Gemini25Agent

logger = logging.getLogger(__name__)
router = APIRouter()

# ---------------------------
# Request Models
# ---------------------------

class StreamRequest(BaseModel):
    prompt: str
    conversation_id: Optional[str] = None
    context: Optional[Dict[str, Any]] = None


# ---------------------------
# Initialize Gemini Agent
# ---------------------------

try:
    gemini_agent = Gemini25Agent()
    agent_available = True
except Exception as e:
    logger.error(f"Failed to initialize Gemini agent: {e}")
    agent_available = False


# ---------------------------
# Auth Dependency
# ---------------------------

async def get_auth_context(request: Request) -> Dict[str, Any]:
    """Authenticate request using auth_manager"""
    return auth_manager.validate_request(request)


# ---------------------------
# Service Status
# ---------------------------

@router.get("/")
async def get_stream_status():
    """Get streaming service status"""
    return {
        "status": "Streaming service is running",
        "agent_available": agent_available,
        "features": [
            "real_time_ai_streaming",
            "chat_streaming",
            "progress_events",
            "api_key_authentication",
            "stateless_execution"
        ],
        "version": "2.1.0",
    }


# ---------------------------
# 1️⃣ Prompt Streaming Endpoint
# ---------------------------

@router.post("/")
async def stream_agent_response(
    request: StreamRequest,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Stream AI model responses for a given prompt with progress events"""
    if not agent_available:
        raise HTTPException(status_code=503, detail="AI agent not available")

    user_id = auth_context.get("user_id")

    logger.info(f"[Stream] Starting streaming for user {user_id}")

    async def generate_stream():
        try:
            yield _sse("status", {"message": "Initializing AI stream..."})
            await asyncio.sleep(0.2)
            yield _sse("progress", {"progress": 0.1, "message": "Analyzing prompt..."})

            stream = await gemini_agent.generate_response(request.prompt, stream=True)

            progress = 0.15
            async for chunk in stream:
                content = chunk.get("content", "")
                if content.strip():
                    yield _sse("token", {"content": content})

                # Increment progress gradually
                progress = min(progress + 0.03, 0.9)
                yield _sse("progress", {"progress": progress})
                await asyncio.sleep(0.04)

            yield _sse("progress", {"progress": 1.0, "message": "Completed"})
            yield _sse("done", {
                "timestamp": datetime.utcnow().isoformat(),
                "user_id": user_id,
                "service": "ai.stream.service"
            })

        except Exception as e:
            logger.error(f"Error during AI streaming: {e}")
            yield _sse("error", {"message": str(e)})

    return StreamingResponse(
        generate_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
        },
    )


# ---------------------------
# 2️⃣ Chat Streaming Endpoint
# ---------------------------

@router.post("/chat")
async def stream_chat_response(
    request: StreamRequest,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Stream chat responses with live token and progress events"""
    if not agent_available:
        raise HTTPException(status_code=503, detail="AI agent not available")

    user_id = auth_context.get("user_id")

    logger.info(f"[Chat Stream] Starting chat stream for user {user_id}")

    async def generate_chat_stream():
        try:
            yield _sse("status", {"message": "Analyzing conversation..."})
            await asyncio.sleep(0.3)
            yield _sse("progress", {"progress": 0.2, "message": "Generating chat response..."})

            response = await gemini_agent.chat_response(request.prompt)

            if response["status"] == "success":
                full_text = response["response"]
                words = full_text.split()
                total_words = len(words)

                for i, word in enumerate(words):
                    progress = round((i + 1) / total_words, 2)
                    yield _sse("token", {"content": word})
                    if i % 5 == 0:
                        yield _sse("progress", {"progress": progress})
                    await asyncio.sleep(0.03)

                yield _sse("done", {
                    "timestamp": datetime.utcnow().isoformat(),
                    "user_id": user_id,
                    "service": "ai.stream.service"
                })
            else:
                yield _sse("error", {"message": response.get("error", "Unknown error")})

        except Exception as e:
            logger.error(f"Error in chat streaming: {e}")
            yield _sse("error", {"message": str(e)})

    return StreamingResponse(
        generate_chat_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
        },
    )


# ---------------------------
# 3️⃣ Publish / Heartbeat Signal
# ---------------------------

@router.post("/publish")
async def publish_stream_signal(
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Health check signal for stream service"""
    user_id = auth_context.get("user_id", "system")
    return {
        "status": "success",
        "message": "Streaming service is healthy and ready.",
        "metadata": {
            "timestamp": datetime.utcnow().isoformat(),
            "service": "ai.stream.service",
            "version": "2.1.0",
            "user_id": user_id,
        },
    }


# ---------------------------
# Utility: SSE Formatter
# ---------------------------

def _sse(event_type: str, data: Dict[str, Any]) -> str:
    """Format a server-sent event (SSE) line"""
    return f"data: {json.dumps({'type': event_type, **data})}\n\n"
