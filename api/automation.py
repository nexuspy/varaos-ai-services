from fastapi import APIRouter, HTTPException, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional, Dict, Any
import json
import logging
import asyncio
from datetime import datetime
from shared.auth import auth_manager
from agents.automation_builder_agent import AutomationBuilderAgent
from models.automation_spec import AutomationSpec

logger = logging.getLogger(__name__)
router = APIRouter()

# ---------------------------
# Initialize Builder Agent
# ---------------------------

try:
    builder_agent = AutomationBuilderAgent()
    builder_available = True
except Exception as e:
    logger.error(f"Failed to initialize automation builder agent: {e}")
    builder_available = False


# ---------------------------
# Request Models
# ---------------------------

class CreateDraftRequest(BaseModel):
    prompt: str
    context: Optional[Dict[str, Any]] = None
    stream: bool = False


class RefineRequest(BaseModel):
    automation_spec: Dict[str, Any]
    feedback: str
    context: Optional[Dict[str, Any]] = None


class FinalizeRequest(BaseModel):
    automation_spec: Dict[str, Any]
    name: Optional[str] = None
    description: Optional[str] = None


# ---------------------------
# Auth Dependency
# ---------------------------

async def get_auth_context(request: Request) -> Dict[str, Any]:
    """Authenticate request via API key"""
    return auth_manager.validate_request(request)


# ---------------------------
# Utility: SSE Formatter
# ---------------------------

def _sse(event_type: str, data: Dict[str, Any]) -> str:
    """Format data as SSE (Server-Sent Event) line"""
    return f"data: {json.dumps({'type': event_type, **data})}\n\n"


# ---------------------------
# Routes
# ---------------------------

@router.get("/")
async def get_automation_status():
    """Service heartbeat"""
    return {
        "status": "Automation builder service is running",
        "builder_available": builder_available,
        "features": [
            "prompt_to_automation",
            "refinement",
            "validation",
            "preview_generation",
            "api_key_authentication",
            "stepper_streaming",
            "progress_events"
        ],
        "version": "2.1.0",
    }


# === 1️⃣ Create Automation Draft (Streaming Version) ===

@router.post("/draft")
async def create_automation_draft(
    request: CreateDraftRequest,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Create a new automation draft (streaming or standard mode)"""
    if not builder_available:
        raise HTTPException(status_code=503, detail="Automation builder unavailable")

    user_id = auth_context.get("user_id")

    if not request.stream:
        # Standard synchronous draft creation
        try:
            result = await builder_agent.build_automation_from_prompt(request.prompt, request.context)

            if result["status"] == "error":
                raise HTTPException(status_code=500, detail=result["error"])

            automation_spec = result["automation_spec"]
            validation = result["validation"]
            preview = builder_agent.get_automation_preview(automation_spec)

            return {
                "status": "success",
                "automation_spec": automation_spec.dict(),
                "validation": validation,
                "preview": preview,
                "metadata": {
                    "timestamp": datetime.utcnow().isoformat(),
                    "service": "ai.automation.builder",
                    "version": "2.1.0",
                    "user_id": user_id,
                },
            }

        except Exception as e:
            logger.error(f"Error creating automation draft: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    # Streaming step-by-step simulation for better UX
    async def generate_stream():
        try:
            steps = [
                "Analyzing prompt and extracting intent",
                "Identifying tools and APIs required",
                "Designing workflow sequence",
                "Creating draft automation spec",
                "Validating logic and dependencies",
                "Generating preview and output summary"
            ]

            total_steps = len(steps)
            for i, step in enumerate(steps):
                yield _sse("step", {"step": step, "progress": (i + 1) / total_steps})
                await asyncio.sleep(0.6)

            yield _sse("status", {"message": "Generating automation draft..."})
            result = await builder_agent.build_automation_from_prompt(request.prompt, request.context)

            if result["status"] == "error":
                yield _sse("error", {"message": result["error"]})
                return

            spec = result["automation_spec"]
            validation = result["validation"]
            preview = builder_agent.get_automation_preview(spec)

            yield _sse("complete", {
                "automation_spec": spec.dict(),
                "validation": validation,
                "preview": preview,
                "metadata": {
                    "timestamp": datetime.utcnow().isoformat(),
                    "user_id": user_id,
                    "service": "ai.automation.builder"
                }
            })
            yield "data: [DONE]\n\n"

        except Exception as e:
            logger.error(f"Error streaming automation draft: {e}")
            yield _sse("error", {"message": str(e)})

    return StreamingResponse(generate_stream(), media_type="text/event-stream")


# === 2️⃣ Refine Existing Automation (Streaming) ===

@router.post("/refine")
async def refine_automation(
    request: RefineRequest,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Refine automation based on feedback, streamed for visual UX"""
    if not builder_available:
        raise HTTPException(status_code=503, detail="Automation builder unavailable")

    user_id = auth_context.get("user_id")

    async def generate_stream():
        try:
            steps = [
                "Reading current automation spec",
                "Analyzing feedback context",
                "Applying logical improvements",
                "Updating action flow",
                "Revalidating automation",
                "Generating refined preview"
            ]

            total_steps = len(steps)
            for i, step in enumerate(steps):
                yield _sse("step", {"step": step, "progress": (i + 1) / total_steps})
                await asyncio.sleep(0.6)

            spec = AutomationSpec.from_dict(request.automation_spec)
            result = await builder_agent.refine_automation(spec, request.feedback, request.context)

            if result["status"] == "error":
                yield _sse("error", {"message": result["error"]})
                return

            refined_spec = result["automation_spec"]
            validation = result["validation"]
            preview = builder_agent.get_automation_preview(refined_spec)

            yield _sse("complete", {
                "refined_spec": refined_spec.dict(),
                "validation": validation,
                "preview": preview,
                "metadata": {
                    "timestamp": datetime.utcnow().isoformat(),
                    "user_id": user_id,
                    "service": "ai.automation.builder"
                }
            })
            yield "data: [DONE]\n\n"

        except Exception as e:
            logger.error(f"Error streaming automation refinement: {e}")
            yield _sse("error", {"message": str(e)})

    return StreamingResponse(generate_stream(), media_type="text/event-stream")


# === 3️⃣ Validate / Finalize Automation ===

@router.post("/finalize")
async def finalize_automation(
    request: FinalizeRequest,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Validate and finalize a complete automation before publishing"""
    try:
        user_id = auth_context.get("user_id")

        spec = AutomationSpec.from_dict(request.automation_spec)
        validation = await builder_agent._validate_spec(spec)

        if not validation["valid"]:
            raise HTTPException(status_code=400, detail=f"Validation failed: {validation['errors']}")

        if request.name:
            spec.name = request.name
        if request.description:
            spec.description = request.description

        spec.draft = False
        spec.updated_at = datetime.utcnow()

        preview = builder_agent.get_automation_preview(spec)

        return {
            "status": "success",
            "automation_spec": spec.dict(),
            "validation": validation,
            "preview": preview,
            "metadata": {
                "timestamp": datetime.utcnow().isoformat(),
                "service": "ai.automation.builder",
                "version": "2.1.0",
                "user_id": user_id,
            },
        }

    except Exception as e:
        logger.error(f"Error finalizing automation: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# === 4️⃣ Publish Automation (Signal Only) ===

@router.post("/publish")
async def publish_automation_signal(
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Signal that the automation is ready for publishing"""
    user_id = auth_context.get("user_id", "system")
    return {
        "status": "success",
        "message": "Automation publish signal acknowledged.",
        "metadata": {
            "timestamp": datetime.utcnow().isoformat(),
            "service": "ai.automation.builder",
            "version": "2.1.0",
            "user_id": user_id,
        },
    }
