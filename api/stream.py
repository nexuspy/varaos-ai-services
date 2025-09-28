from fastapi import APIRouter, HTTPException, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional, Dict, Any
import json
import logging
from shared.auth import auth_manager
from shared.cache import cache_manager
from agents.gemini2_5_agent import Gemini25Agent

logger = logging.getLogger(__name__)
router = APIRouter()

# Request models
class StreamRequest(BaseModel):
    prompt: str
    user_id: Optional[str] = None
    conversation_id: Optional[str] = None

# Initialize Gemini agent
try:
    gemini_agent = Gemini25Agent()
    agent_available = True
except Exception as e:
    logger.error(f"Failed to initialize Gemini agent: {e}")
    agent_available = False

async def get_auth_context(request: Request) -> Dict[str, Any]:
    """Dependency to get authenticated user context"""
    return auth_manager.validate_request(request)

@router.get("/")
async def get_stream_status():
    """Get streaming service status"""
    return {
        "status": "Streaming service is running",
        "agent_available": agent_available,
        "endpoint": "POST /api/stream/ to start streaming",
        "features": ["real_time_ai_streaming", "conversation_caching"]
    }

@router.post("/")
async def stream_agent(
    request: StreamRequest,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Start streaming AI response"""
    if not agent_available:
        raise HTTPException(status_code=503, detail="AI agent not available")
    
    try:
        user_id = auth_context["user_id"]
        if request.user_id:
            user_id = request.user_id
        
        # Check rate limiting
        if not cache_manager.check_rate_limit(user_id):
            raise HTTPException(status_code=429, detail="Rate limit exceeded")
        
        return StreamingResponse(
            stream_ai_response(request.prompt, user_id, request.conversation_id),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "Access-Control-Allow-Origin": "*"
            }
        )
        
    except Exception as e:
        logger.error(f"Error starting stream: {e}")
        raise HTTPException(status_code=500, detail=str(e))

async def stream_ai_response(prompt: str, user_id: str, conversation_id: Optional[str] = None):
    """Stream AI response tokens"""
    try:
        # Start streaming
        yield "data: Starting AI response...\n\n"
        
        # Use Gemini agent for streaming
        response = await gemini_agent.generate_response(prompt, stream=True)
        
        if response["status"] == "success":
            # Stream the response
            full_response = response["response"]
            words = full_response.split()
            
            for i, word in enumerate(words):
                # Send each word as a token
                yield f"data: {word}\n\n"
                
                # Add small delay for realistic streaming effect
                import asyncio
                await asyncio.sleep(0.05)
            
            # Send completion signal
            yield "data: [DONE]\n\n"
            
            # Cache conversation if conversation_id provided
            if conversation_id:
                cache_manager.cache_conversation(
                    user_id,
                    conversation_id,
                    {
                        "prompt": prompt,
                        "response": full_response,
                        "timestamp": asyncio.get_event_loop().time(),
                        "streamed": True
                    }
                )
                
                # Cache token usage
                usage = response.get("usage", {})
                if usage:
                    cache_manager.set_user_tokens(
                        user_id,
                        usage.get("response_tokens", 0),
                        response["model"]
                    )
        else:
            yield f"data: Error: {response.get('error', 'Unknown error')}\n\n"
            
    except Exception as e:
        logger.error(f"Error in streaming: {e}")
        yield f"data: Error: {str(e)}\n\n"

@router.post("/chat-stream")
async def stream_chat(
    request: StreamRequest,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Stream chat response with conversation history"""
    if not agent_available:
        raise HTTPException(status_code=503, detail="AI agent not available")
    
    try:
        user_id = auth_context["user_id"]
        if request.user_id:
            user_id = request.user_id
        
        # Check rate limiting
        if not cache_manager.check_rate_limit(user_id):
            raise HTTPException(status_code=429, detail="Rate limit exceeded")
        
        return StreamingResponse(
            stream_chat_response(request.prompt, user_id, request.conversation_id),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "Access-Control-Allow-Origin": "*"
            }
        )
        
    except Exception as e:
        logger.error(f"Error starting chat stream: {e}")
        raise HTTPException(status_code=500, detail=str(e))

async def stream_chat_response(message: str, user_id: str, conversation_id: Optional[str] = None):
    """Stream chat response with conversation context"""
    try:
        # yield "data: Processing chat message...\n\n"
        
        # Use Gemini agent for chat response
        response = await gemini_agent.chat_response(message)
        
        if response["status"] == "success":
            # Stream the response
            full_response = response["response"]
            words = full_response.split()
            
            for word in words:
                yield f"data: {word} \n\n"
                import asyncio
                await asyncio.sleep(0.05)
            
            yield "data: [DONE]\n\n"
            
            # Cache conversation if conversation_id provided
            if conversation_id:
                cache_manager.cache_conversation(
                    user_id,
                    conversation_id,
                    {
                        "message": message,
                        "response": full_response,
                        "timestamp": asyncio.get_event_loop().time(),
                        "chat_session": True,
                        "streamed": True
                    }
                )
        else:
            yield f"data: Error: {response.get('error', 'Unknown error')}\n\n"
            
    except Exception as e:
        logger.error(f"Error in chat streaming: {e}")
        yield f"data: Error: {str(e)}\n\n"
