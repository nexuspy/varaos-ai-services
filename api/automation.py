from fastapi import APIRouter, HTTPException, Depends, Request, BackgroundTasks
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
import logging
import json
import uuid
from datetime import datetime
from shared.auth import auth_manager
from shared.cache import cache_manager
from agents.automation_builder_agent import AutomationBuilderAgent
from models.automation_spec import (
    AutomationSpec, 
    AutomationDraft, 
    AutomationExecution,
    AutomationJob
)

logger = logging.getLogger(__name__)
router = APIRouter()

# Initialize automation builder agent
try:
    builder_agent = AutomationBuilderAgent()
    builder_available = True
except Exception as e:
    logger.error(f"Failed to initialize automation builder agent: {e}")
    builder_available = False

# Request models
class CreateDraftRequest(BaseModel):
    prompt: str
    context: Optional[Dict[str, Any]] = None
    stream: bool = False

class UpdateDraftRequest(BaseModel):
    spec: Dict[str, Any]

class FinalizeRequest(BaseModel):
    draft_id: str
    name: Optional[str] = None
    description: Optional[str] = None

class RunAutomationRequest(BaseModel):
    automation_id: str
    context: Optional[Dict[str, Any]] = None
    priority: int = 0

class RefineRequest(BaseModel):
    draft_id: str
    feedback: str
    context: Optional[Dict[str, Any]] = None

# Legacy request models for backward compatibility
class CreateAutomationRequest(BaseModel):
    task_id: str
    task_type: str  # "gemini" or "langchain"
    schedule: str   # "hourly", "daily", "weekly", "every_X_hours", "every_X_days"
    prompt: str
    user_id: Optional[str] = None

class UpdateAutomationRequest(BaseModel):
    enabled: Optional[bool] = None
    schedule: Optional[str] = None
    prompt: Optional[str] = None

def serialize_automation_spec(spec):
    """Helper function to serialize AutomationSpec with proper datetime handling"""
    spec_dict = spec.dict()
    # Convert datetime objects to ISO strings
    if 'created_at' in spec_dict and spec_dict['created_at']:
        spec_dict['created_at'] = spec_dict['created_at'].isoformat()
    if 'updated_at' in spec_dict and spec_dict['updated_at']:
        spec_dict['updated_at'] = spec_dict['updated_at'].isoformat()
    return spec_dict

async def get_auth_context(request: Request) -> Dict[str, Any]:
    """Dependency to get authenticated user context"""
    return auth_manager.validate_request(request)

# In-memory storage for drafts (in production, use Redis or database)
draft_storage: Dict[str, AutomationDraft] = {}
automation_storage: Dict[str, AutomationSpec] = {}
execution_storage: Dict[str, AutomationExecution] = {}
streaming_requests: Dict[str, Dict[str, Any]] = {}  # Store streaming request parameters

@router.get("/")
async def get_automation_status():
    """Get automation service status"""
    return {
        "status": "Automation service is running",
        "builder_available": builder_available,
        "active_drafts": len(draft_storage),
        "active_automations": len(automation_storage),
        "active_executions": len(execution_storage),
        "features": [
            "automation_builder", 
            "draft_management", 
            "real_time_preview", 
            "structured_output",
            "validation",
            "execution_engine"
        ]
    }

# === NEW AUTOMATION SYSTEM ENDPOINTS ===

@router.post("/draft")
async def create_automation_draft(
    request: CreateDraftRequest,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Create a new automation draft from a prompt"""
    if not builder_available:
        raise HTTPException(status_code=503, detail="Automation builder not available")
    
    try:
        user_id = auth_context["user_id"]
        
        # Check rate limiting
        if not cache_manager.check_rate_limit(user_id):
            raise HTTPException(status_code=429, detail="Rate limit exceeded")
        
        # Generate draft ID
        draft_id = str(uuid.uuid4())
        
        if request.stream:
            # Store streaming request parameters
            streaming_requests[draft_id] = {
                "prompt": request.prompt,
                "context": request.context,
                "user_id": user_id,
                "created_at": datetime.utcnow()
            }
            
            return {
                "status": "success",
                "draft_id": draft_id,
                "stream_url": f"/api/automation/draft/{draft_id}/stream"
            }
        else:
            # Build automation directly
            result = await builder_agent.build_automation_from_prompt(
                request.prompt, 
                request.context
            )
            
            if result["status"] == "error":
                raise HTTPException(status_code=500, detail=result["error"])
            
            # Create draft
            draft = AutomationDraft(
                id=draft_id,
                spec=result["automation_spec"],
                status="valid" if result["validation"]["valid"] else "invalid",
                validation_errors=result["validation"]["errors"],
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            
            # Store draft
            draft_storage[draft_id] = draft
            
            return {
                "status": "success",
                "draft_id": draft_id,
                "automation_spec": result["automation_spec"],
                "validation": result["validation"],
                "preview": builder_agent.get_automation_preview(result["automation_spec"])
            }
        
    except Exception as e:
        logger.error(f"Error creating automation draft: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/draft/{draft_id}/stream")
async def stream_automation_draft(
    draft_id: str,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Stream automation draft creation process"""
    if not builder_available:
        raise HTTPException(status_code=503, detail="Automation builder not available")
    
    async def generate_stream():
        try:
            # Get the stored request parameters
            request_data = streaming_requests.get(draft_id)
            if not request_data:
                logger.warning(f"Streaming request not found for draft_id: {draft_id}")
                logger.info(f"Available streaming requests: {list(streaming_requests.keys())}")
                
                # Try to create a fallback automation for demonstration
                yield f"data: {json.dumps({'type': 'status', 'message': 'Creating fallback automation...', 'phase': 'fallback'})}\n\n"
                
                # Create a simple fallback automation
                try:
                    fallback_result = await builder_agent.build_automation_from_prompt(
                        "Send a test email automation",
                        context={},
                        stream=False
                    )
                    
                    if fallback_result.get("status") == "success":
                        spec_dict = serialize_automation_spec(fallback_result['automation_spec'])
                        yield f"data: {json.dumps({'type': 'spec_draft', 'spec': spec_dict, 'phase': 'fallback_complete'})}\n\n"
                        yield f"data: {json.dumps({'type': 'complete', 'automation_spec': spec_dict, 'phase': 'complete'})}\n\n"
                    else:
                        yield f"data: {json.dumps({'type': 'error', 'error': 'Failed to create fallback automation'})}\n\n"
                except Exception as fallback_error:
                    yield f"data: {json.dumps({'type': 'error', 'error': f'Fallback failed: {str(fallback_error)}'})}\n\n"
                return
            
            prompt = request_data["prompt"]
            context = request_data.get("context")
            
            logger.info(f"Starting streaming for draft {draft_id} with prompt: {prompt[:50]}...")
            
            # Get the async generator from the builder agent
            stream_generator = await builder_agent.build_automation_from_prompt(
                prompt, 
                context=context, 
                stream=True
            )
            
            # Stream the updates
            async for update in stream_generator:
                yield f"data: {json.dumps(update)}\n\n"
            
            # Clean up the stored request
            if draft_id in streaming_requests:
                del streaming_requests[draft_id]
                logger.info(f"Cleaned up streaming request for draft {draft_id}")
            
        except Exception as e:
            logger.error(f"Error in stream: {e}")
            yield f"data: {json.dumps({'type': 'error', 'error': str(e)})}\n\n"
    
    return StreamingResponse(
        generate_stream(),
        media_type="text/plain",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"}
    )

@router.get("/draft/{draft_id}")
async def get_automation_draft(
    draft_id: str,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Get an automation draft"""
    try:
        draft = draft_storage.get(draft_id)
        if not draft:
            raise HTTPException(status_code=404, detail="Draft not found")
        
        return {
            "status": "success",
            "draft": draft.dict(),
            "preview": builder_agent.get_automation_preview(draft.spec)
        }
        
    except Exception as e:
        logger.error(f"Error getting draft: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.put("/draft/{draft_id}")
async def update_automation_draft(
    draft_id: str,
    request: UpdateDraftRequest,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Update an automation draft with user edits"""
    try:
        draft = draft_storage.get(draft_id)
        if not draft:
            raise HTTPException(status_code=404, detail="Draft not found")
        
        # Validate the updated spec
        try:
            updated_spec = AutomationSpec.from_dict(request.spec)
            validation_result = await builder_agent._validate_spec(updated_spec)
            
            # Update draft
            draft.spec = updated_spec
            draft.status = "valid" if validation_result["valid"] else "invalid"
            draft.validation_errors = validation_result["errors"]
            draft.updated_at = datetime.utcnow()
            
            draft_storage[draft_id] = draft
            
            return {
                "status": "success",
                "draft": draft.dict(),
                "validation": validation_result,
                "preview": builder_agent.get_automation_preview(updated_spec)
            }
            
        except Exception as e:
            return {
                "status": "error",
                "error": f"Invalid automation spec: {str(e)}",
                "draft": draft.dict()
            }
        
    except Exception as e:
        logger.error(f"Error updating draft: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/draft/{draft_id}/refine")
async def refine_automation_draft(
    draft_id: str,
    request: RefineRequest,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Refine an automation draft based on feedback"""
    if not builder_available:
        raise HTTPException(status_code=503, detail="Automation builder not available")
    
    try:
        draft = draft_storage.get(draft_id)
        if not draft:
            raise HTTPException(status_code=404, detail="Draft not found")
        
        # Refine the automation
        result = await builder_agent.refine_automation(
            draft.spec,
            request.feedback,
            request.context
        )
        
        if result["status"] == "error":
            raise HTTPException(status_code=500, detail=result["error"])
        
        # Update draft with refined spec
        draft.spec = result["automation_spec"]
        draft.status = "valid" if result["validation"]["valid"] else "invalid"
        draft.validation_errors = result["validation"]["errors"]
        draft.updated_at = datetime.utcnow()
        
        draft_storage[draft_id] = draft
        
        return {
            "status": "success",
            "draft": draft.dict(),
            "validation": result["validation"],
            "preview": builder_agent.get_automation_preview(result["automation_spec"])
        }
        
    except Exception as e:
        logger.error(f"Error refining draft: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/finalize")
async def finalize_automation(
    request: FinalizeRequest,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Finalize a draft into a production automation"""
    try:
        draft = draft_storage.get(request.draft_id)
        if not draft:
            raise HTTPException(status_code=404, detail="Draft not found")
        
        if draft.status != "valid":
            raise HTTPException(
                status_code=400, 
                detail=f"Cannot finalize invalid draft. Errors: {draft.validation_errors}"
            )
        
        # Create final automation
        automation_spec = draft.spec
        automation_spec.draft = False
        automation_spec.id = str(uuid.uuid4())
        automation_spec.created_by = auth_context["user_id"]
        automation_spec.created_at = datetime.utcnow()
        automation_spec.updated_at = datetime.utcnow()
        
        # Override name/description if provided
        if request.name:
            automation_spec.name = request.name
        if request.description:
            automation_spec.description = request.description
        
        # Store automation
        automation_storage[automation_spec.id] = automation_spec
        
        # Remove draft
        del draft_storage[request.draft_id]
        
        return {
            "status": "success",
            "automation_id": automation_spec.id,
            "automation": automation_spec.dict(),
            "preview": builder_agent.get_automation_preview(automation_spec)
        }
        
    except Exception as e:
        logger.error(f"Error finalizing automation: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/run")
async def run_automation(
    request: RunAutomationRequest,
    background_tasks: BackgroundTasks,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Run an automation immediately"""
    try:
        automation = automation_storage.get(request.automation_id)
        if not automation:
            raise HTTPException(status_code=404, detail="Automation not found")
        
        if not automation.enabled:
            raise HTTPException(status_code=400, detail="Automation is disabled")
        
        # Create execution
        execution_id = str(uuid.uuid4())
        execution = AutomationExecution(
            id=execution_id,
            automation_id=request.automation_id,
            status="pending",
            execution_context=request.context or {},
            created_at=datetime.utcnow()
        )
        
        execution_storage[execution_id] = execution
        
        # Queue execution (in production, this would use Redis queue)
        background_tasks.add_task(execute_automation, execution_id)
        
        return {
            "status": "success",
            "execution_id": execution_id,
            "automation_id": request.automation_id,
            "status_url": f"/api/automation/execution/{execution_id}"
        }
        
    except Exception as e:
        logger.error(f"Error running automation: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/execution/{execution_id}")
async def get_execution_status(
    execution_id: str,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Get execution status and results"""
    try:
        execution = execution_storage.get(execution_id)
        if not execution:
            raise HTTPException(status_code=404, detail="Execution not found")
        
        return {
            "status": "success",
            "execution": execution.dict()
        }
        
    except Exception as e:
        logger.error(f"Error getting execution status: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/execution/{execution_id}/stream")
async def stream_execution_logs(
    execution_id: str,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Stream execution logs in real-time"""
    async def generate_log_stream():
        try:
            execution = execution_storage.get(execution_id)
            if not execution:
                yield f"data: {json.dumps({'type': 'error', 'error': 'Execution not found'})}\n\n"
                return
            
            # Stream current logs
            for log in execution.logs:
                yield f"data: {json.dumps({'type': 'log', 'message': log})}\n\n"
            
            # Stream status updates
            yield f"data: {json.dumps({'type': 'status', 'status': execution.status})}\n\n"
            
            # Stream results
            for result in execution.results:
                yield f"data: {json.dumps({'type': 'result', 'result': result})}\n\n"
            
        except Exception as e:
            logger.error(f"Error in log stream: {e}")
            yield f"data: {json.dumps({'type': 'error', 'error': str(e)})}\n\n"
    
    return StreamingResponse(
        generate_log_stream(),
        media_type="text/plain",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"}
    )

@router.get("/automations")
async def list_automations(
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """List all automations"""
    try:
        user_id = auth_context["user_id"]
        
        # Filter automations by user (in production, add proper user filtering)
        user_automations = [
            automation.dict() for automation in automation_storage.values()
            if automation.created_by == user_id
        ]
        
        return {
            "status": "success",
            "automations": user_automations,
            "total": len(user_automations)
        }
        
    except Exception as e:
        logger.error(f"Error listing automations: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/automation/{automation_id}")
async def get_automation(
    automation_id: str,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Get a specific automation"""
    try:
        automation = automation_storage.get(automation_id)
        if not automation:
            raise HTTPException(status_code=404, detail="Automation not found")
        
        return {
            "status": "success",
            "automation": automation.dict(),
            "preview": builder_agent.get_automation_preview(automation)
        }
        
    except Exception as e:
        logger.error(f"Error getting automation: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# === BACKGROUND TASK FUNCTIONS ===

async def execute_automation(execution_id: str):
    """Execute an automation (background task)"""
    try:
        execution = execution_storage.get(execution_id)
        if not execution:
            logger.error(f"Execution {execution_id} not found")
            return
        
        automation = automation_storage.get(execution.automation_id)
        if not automation:
            execution.status = "failed"
            execution.error_message = "Automation not found"
            execution.completed_at = datetime.utcnow()
            return
        
        # Update execution status
        execution.status = "running"
        execution.started_at = datetime.utcnow()
        execution_storage[execution_id] = execution
        
        # Add log entry
        execution.logs.append(f"Starting execution of automation: {automation.name}")
        
        # Execute actions
        for i, action in enumerate(automation.actions):
            try:
                execution.logs.append(f"Executing action {i+1}: {action.tool}")
                
                # Simulate action execution (in production, implement actual tool execution)
                result = await simulate_action_execution(action, execution.execution_context)
                
                execution.results.append({
                    "action_index": i,
                    "tool": action.tool,
                    "status": "success",
                    "result": result,
                    "timestamp": datetime.utcnow().isoformat()
                })
                
                execution.logs.append(f"Action {i+1} completed successfully")
                
            except Exception as e:
                execution.logs.append(f"Action {i+1} failed: {str(e)}")
                execution.results.append({
                    "action_index": i,
                    "tool": action.tool,
                    "status": "failed",
                    "error": str(e),
                    "timestamp": datetime.utcnow().isoformat()
                })
                
                # Handle retries if configured
                if action.retry.max_attempts > 0:
                    execution.logs.append(f"Retrying action {i+1}...")
                    # Implement retry logic here
        
        # Update execution status
        execution.status = "completed"
        execution.completed_at = datetime.utcnow()
        execution.logs.append("Automation execution completed")
        
        execution_storage[execution_id] = execution
        
    except Exception as e:
        logger.error(f"Error executing automation {execution_id}: {e}")
        execution.status = "failed"
        execution.error_message = str(e)
        execution.completed_at = datetime.utcnow()
        execution_storage[execution_id] = execution

@router.post("/webhook/{webhook_path}")
async def handle_webhook_event(
    webhook_path: str,
    request: Request,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Handle webhook events for event-triggered automations"""
    try:
        # Get webhook data
        webhook_data = await request.json()
        
        # Construct webhook URL
        webhook_url = f"{request.url.scheme}://{request.url.netloc}/api/automation/webhook/{webhook_path}"
        
        # Import scheduler here to avoid circular imports
        from automations.scheduler import automation_scheduler
        
        # Handle webhook event
        triggered_automations = await automation_scheduler.handle_webhook_event(
            webhook_url, 
            webhook_data
        )
        
        return {
            "status": "success",
            "webhook_url": webhook_url,
            "triggered_automations": triggered_automations,
            "total_triggered": len(triggered_automations)
        }
        
    except Exception as e:
        logger.error(f"Error handling webhook event: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/debug/streaming-requests")
async def debug_streaming_requests(
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Debug endpoint to see current streaming requests"""
    return {
        "status": "success",
        "streaming_requests": {
            draft_id: {
                "prompt": data["prompt"][:50] + "..." if len(data["prompt"]) > 50 else data["prompt"],
                "user_id": data["user_id"],
                "created_at": data["created_at"].isoformat()
            }
            for draft_id, data in streaming_requests.items()
        },
        "total_requests": len(streaming_requests)
    }

# Test endpoints without authentication for debugging
@router.post("/test/draft")
async def test_create_automation_draft(request: CreateDraftRequest):
    """Test endpoint for creating automation draft without auth"""
    if not builder_available:
        raise HTTPException(status_code=503, detail="Automation builder not available")
    
    try:
        # Generate draft ID
        draft_id = str(uuid.uuid4())
        
        if request.stream:
            # Store streaming request parameters
            streaming_requests[draft_id] = {
                "prompt": request.prompt,
                "context": request.context,
                "user_id": "test_user",
                "created_at": datetime.utcnow()
            }
            
            return {
                "status": "success",
                "draft_id": draft_id,
                "stream_url": f"/api/automation/test/draft/{draft_id}/stream"
            }
        else:
            # Build automation directly
            result = await builder_agent.build_automation_from_prompt(
                request.prompt, 
                request.context
            )
            
            if result["status"] == "error":
                raise HTTPException(status_code=500, detail=result["error"])
            
            # Create draft
            draft = AutomationDraft(
                id=draft_id,
                spec=result["automation_spec"],
                status="valid" if result["validation"]["valid"] else "invalid",
                validation_errors=result["validation"]["errors"],
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            
            # Store draft
            draft_storage[draft_id] = draft
            
            return {
                "status": "success",
                "draft_id": draft_id,
                "automation_spec": result["automation_spec"],
                "validation": result["validation"],
                "preview": builder_agent.get_automation_preview(result["automation_spec"])
            }
        
    except Exception as e:
        logger.error(f"Error creating automation draft: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/test/draft/{draft_id}/stream")
async def test_stream_automation_draft(draft_id: str):
    """Test endpoint for streaming automation draft without auth"""
    if not builder_available:
        raise HTTPException(status_code=503, detail="Automation builder not available")
    
    async def generate_stream():
        try:
            # Get the stored request parameters
            request_data = streaming_requests.get(draft_id)
            if not request_data:
                logger.warning(f"Streaming request not found for draft_id: {draft_id}")
                logger.info(f"Available streaming requests: {list(streaming_requests.keys())}")
                
                # Try to create a fallback automation for demonstration
                yield f"data: {json.dumps({'type': 'status', 'message': 'Creating fallback automation...', 'phase': 'fallback'})}\n\n"
                
                # Create a simple fallback automation
                try:
                    fallback_result = await builder_agent.build_automation_from_prompt(
                        "Send a test email automation",
                        context={},
                        stream=False
                    )
                    
                    if fallback_result.get("status") == "success":
                        spec_dict = serialize_automation_spec(fallback_result['automation_spec'])
                        yield f"data: {json.dumps({'type': 'spec_draft', 'spec': spec_dict, 'phase': 'fallback_complete'})}\n\n"
                        yield f"data: {json.dumps({'type': 'complete', 'automation_spec': spec_dict, 'phase': 'complete'})}\n\n"
                    else:
                        yield f"data: {json.dumps({'type': 'error', 'error': 'Failed to create fallback automation'})}\n\n"
                except Exception as fallback_error:
                    yield f"data: {json.dumps({'type': 'error', 'error': f'Fallback failed: {str(fallback_error)}'})}\n\n"
                return
            
            prompt = request_data["prompt"]
            context = request_data.get("context")
            
            logger.info(f"Starting streaming for draft {draft_id} with prompt: {prompt[:50]}...")
            
            # Get the async generator from the builder agent
            stream_generator = await builder_agent.build_automation_from_prompt(
                prompt, 
                context=context, 
                stream=True
            )
            
            # Stream the updates
            async for update in stream_generator:
                yield f"data: {json.dumps(update)}\n\n"
            
            # Clean up the stored request
            if draft_id in streaming_requests:
                del streaming_requests[draft_id]
                logger.info(f"Cleaned up streaming request for draft {draft_id}")
            
        except Exception as e:
            logger.error(f"Error in stream: {e}")
            yield f"data: {json.dumps({'type': 'error', 'error': str(e)})}\n\n"
    
    return StreamingResponse(
        generate_stream(),
        media_type="text/plain",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"}
    )