from fastapi import APIRouter, HTTPException, Depends, Request
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime
import logging

from shared.auth import auth_manager
from agents.gemini2_5_agent import Gemini25Agent  # or your main LLM class

logger = logging.getLogger(__name__)
router = APIRouter()

# ---------------------------
# Initialize AI Agent
# ---------------------------

try:
    title_agent = Gemini25Agent()
    agent_available = True
except Exception as e:
    logger.error(f"Failed to initialize title generator agent: {e}")
    agent_available = False


# ---------------------------
# Request Models
# ---------------------------

class TitleRequest(BaseModel):
    prompt: str
    context: Optional[List[Dict[str, Any]]] = None


# ---------------------------
# Auth Dependency
# ---------------------------

async def get_auth_context(request: Request) -> Dict[str, Any]:
    """Authenticate and return user context."""
    return auth_manager.validate_request(request)


# ---------------------------
# Route
# ---------------------------

@router.post("/generate")
async def generate_chat_title(
    request: TitleRequest,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Generate a clean, short, and descriptive title for a chat based on user input."""
    if not agent_available:
        raise HTTPException(status_code=503, detail="AI title generator not available")

    try:
        user_id = auth_context.get("user_id", "system")
        logger.info(f"[TitleGen] Generating chat title for user: {user_id}")

        # 💡 Prompt engineering for title generation
        system_prompt = (
            "You are a helpful AI assistant that generates short, descriptive titles for chat sessions. "
            "The title should be concise (4–8 words), capitalized, and summarize the core idea of the conversation. "
            "Avoid punctuation like quotes or emojis unless contextually relevant. "
            "Output only the title text, no extra commentary."
        )

        formatted_prompt = (
            f"{system_prompt}\n\n"
            f"User message:\n\"{request.prompt.strip()}\"\n\n"
            "Generate only the title:"
        )

        # 🧠 Generate title using your model abstraction
        response = await title_agent.chat_response(formatted_prompt)

        if response.get("status") != "success":
            raise HTTPException(status_code=500, detail=response.get("error", "LLM generation failed"))

        raw_title = response["response"].strip().strip('"').strip()

        # ✅ Clean up and normalize title
        title = raw_title[:80] if len(raw_title) > 80 else raw_title
        if not title:
            title = "Untitled Chat"

        return {
            "status": "success",
            "title": title,
            "metadata": {
                "timestamp": datetime.utcnow().isoformat(),
                "service": "ai.title.generator",
                "model": "gemini-2.5",
                "user_id": user_id,
            },
        }

    except Exception as e:
        logger.error(f"Error generating chat title: {e}")
        raise HTTPException(status_code=500, detail=str(e))
