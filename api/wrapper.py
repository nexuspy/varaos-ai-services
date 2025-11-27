from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional, Dict, Any
from services.action_executor import ActionExecutor
from shared.auth import auth_manager

router = APIRouter()
executor = ActionExecutor()

class WrapperRequest(BaseModel):
    prompt: str
    context: Optional[Dict[str, Any]] = None

@router.post("/process")
async def process_request(
    request: WrapperRequest,
    auth_context: Dict[str, Any] = Depends(auth_manager.validate_request)
):
    """
    Smart Wrapper Endpoint:
    Analyzes the prompt, determines intent, and executes the appropriate action.
    """
    try:
        result = await executor.process_prompt(request.prompt, request.context)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
