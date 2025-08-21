from fastapi import APIRouter, Request, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional, Dict, Any
import logging
from shared.auth import auth_manager
from shared.cache import cache_manager
from agents.gemini2_5_agent import Gemini25Agent
from langchain_chains.gemini_chain import GeminiLangChainAgent

logger = logging.getLogger(__name__)
router = APIRouter()

# Request models
class AgentRequest(BaseModel):
    prompt: str
    stream: bool = False
    use_langchain: bool = False
    user_id: Optional[str] = None
    conversation_id: Optional[str] = None

class ChatRequest(BaseModel):
    message: str
    user_id: Optional[str] = None
    conversation_id: Optional[str] = None

# Initialize agents
try:
    gemini_agent = Gemini25Agent()
    langchain_agent = GeminiLangChainAgent()
    agents_available = True
except Exception as e:
    logger.error(f"Failed to initialize agents: {e}")
    agents_available = False

async def get_auth_context(request: Request) -> Dict[str, Any]:
    """Dependency to get authenticated user context"""
    return auth_manager.validate_request(request)

@router.get("/")
async def get_agent_status():
    """Get agent service status"""
    return {
        "status": "Agent service is running",
        "agents_available": agents_available,
        "models": ["gemini-2.0-flash-exp"] if agents_available else [],
        "features": ["direct_gemini", "langchain_workflows", "chat_sessions"]
    }

@router.post("/gemini")
async def run_gemini_agent(
    request: AgentRequest,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Run Gemini agent directly"""
    if not agents_available:
        raise HTTPException(status_code=503, detail="AI agents not available")
    
    try:
        user_id = auth_context["user_id"]
        if request.user_id:
            user_id = request.user_id
        
        # Check rate limiting
        if not cache_manager.check_rate_limit(user_id):
            raise HTTPException(status_code=429, detail="Rate limit exceeded")
        
        # Generate response
        result = await gemini_agent.generate_response(
            request.prompt, 
            stream=request.stream
        )
        
        if result["status"] == "success":
            # Cache token usage
            usage = result.get("usage", {})
            if usage:
                cache_manager.set_user_tokens(
                    user_id, 
                    usage.get("response_tokens", 0), 
                    result["model"]
                )
            
            # Cache conversation if conversation_id provided
            if request.conversation_id:
                cache_manager.cache_conversation(
                    user_id,
                    request.conversation_id,
                    {
                        "prompt": request.prompt,
                        "response": result["response"],
                        "timestamp": auth_context["timestamp"]
                    }
                )
        
        return result
        
    except Exception as e:
        logger.error(f"Error in Gemini agent: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/langchain")
async def run_langchain_agent(
    request: AgentRequest,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Run Gemini through LangChain workflow"""
    if not agents_available:
        raise HTTPException(status_code=503, detail="AI agents not available")
    
    try:
        user_id = auth_context["user_id"]
        if request.user_id:
            user_id = request.user_id
        
        # Check rate limiting
        if not cache_manager.check_rate_limit(user_id):
            raise HTTPException(status_code=429, detail="Rate limit exceeded")
        
        # Generate response through LangChain
        result = await langchain_agent.process_message(
            request.prompt, 
            user_id=user_id
        )
        
        if result["status"] == "success":
            # Cache conversation if conversation_id provided
            if request.conversation_id:
                cache_manager.cache_conversation(
                    user_id,
                    request.conversation_id,
                    {
                        "prompt": request.prompt,
                        "response": result["response"],
                        "timestamp": auth_context["timestamp"],
                        "langchain": True
                    }
                )
        
        return result
        
    except Exception as e:
        logger.error(f"Error in LangChain agent: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/chat")
async def chat_with_agent(
    request: ChatRequest,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Chat with agent (maintains conversation history)"""
    if not agents_available:
        raise HTTPException(status_code=503, detail="AI agents not available")
    
    try:
        user_id = auth_context["user_id"]
        if request.user_id:
            user_id = request.user_id
        
        # Check rate limiting
        if not cache_manager.check_rate_limit(user_id):
            raise HTTPException(status_code=429, detail="Rate limit exceeded")
        
        # Generate chat response
        result = await gemini_agent.chat_response(request.message)
        
        if result["status"] == "success":
            # Cache conversation if conversation_id provided
            if request.conversation_id:
                cache_manager.cache_conversation(
                    user_id,
                    request.conversation_id,
                    {
                        "message": request.message,
                        "response": result["response"],
                        "timestamp": auth_context["timestamp"],
                        "chat_session": True
                    }
                )
        
        return result
        
    except Exception as e:
        logger.error(f"Error in chat: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/conversation/{conversation_id}")
async def get_conversation(
    conversation_id: str,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Get cached conversation"""
    try:
        user_id = auth_context["user_id"]
        
        conversation = cache_manager.get_conversation(user_id, conversation_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
        
        return conversation
        
    except Exception as e:
        logger.error(f"Error getting conversation: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/usage/{user_id}")
async def get_user_usage(
    user_id: str,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Get user token usage"""
    try:
        # Check if requesting user can access this data
        requesting_user = auth_context["user_id"]
        if requesting_user != user_id:
            # TODO: Add admin check here
            raise HTTPException(status_code=403, detail="Access denied")
        
        usage = cache_manager.get_user_tokens(user_id)
        return usage
        
    except Exception as e:
        logger.error(f"Error getting usage: {e}")
        raise HTTPException(status_code=500, detail=str(e))
