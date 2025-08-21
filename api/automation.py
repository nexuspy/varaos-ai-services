from fastapi import APIRouter, HTTPException, Depends, Request
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
import logging
from shared.auth import auth_manager
from automations.agent_runner import automation_runner, AutomationTask

logger = logging.getLogger(__name__)
router = APIRouter()

# Request models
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

async def get_auth_context(request: Request) -> Dict[str, Any]:
    """Dependency to get authenticated user context"""
    return auth_manager.validate_request(request)

@router.get("/")
async def get_automation_status():
    """Get automation service status"""
    return {
        "status": "Automation service is running",
        "runner_running": automation_runner.running,
        "agents_available": automation_runner.agents_available,
        "active_tasks": len(automation_runner.tasks),
        "features": ["scheduled_automations", "background_agent_runs", "task_management"]
    }

@router.post("/start")
async def start_automation_runner(
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Start the automation runner"""
    try:
        await automation_runner.start()
        return {"status": "success", "message": "Automation runner started"}
    except Exception as e:
        logger.error(f"Error starting automation runner: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/stop")
async def stop_automation_runner(
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Stop the automation runner"""
    try:
        await automation_runner.stop()
        return {"status": "success", "message": "Automation runner stopped"}
    except Exception as e:
        logger.error(f"Error stopping automation runner: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/task")
async def create_automation_task(
    request: CreateAutomationRequest,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Create a new automation task"""
    try:
        user_id = auth_context["user_id"]
        if request.user_id:
            user_id = request.user_id
        
        # Validate task type
        if request.task_type not in ["gemini", "langchain"]:
            raise HTTPException(status_code=400, detail="Invalid task type. Must be 'gemini' or 'langchain'")
        
        # Validate schedule
        valid_schedules = ["hourly", "daily", "weekly"]
        if not request.schedule.startswith("every_") and request.schedule not in valid_schedules:
            raise HTTPException(status_code=400, detail="Invalid schedule format")
        
        # Create automation task
        task = AutomationTask(
            task_id=request.task_id,
            task_type=request.task_type,
            schedule=request.schedule,
            prompt=request.prompt,
            user_id=user_id
        )
        
        # Add to automation runner
        success = automation_runner.add_task(task)
        if not success:
            raise HTTPException(status_code=500, detail="Failed to create automation task")
        
        return {
            "status": "success",
            "message": "Automation task created",
            "task": task.to_dict()
        }
        
    except Exception as e:
        logger.error(f"Error creating automation task: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/task/{task_id}")
async def get_automation_task(
    task_id: str,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Get a specific automation task"""
    try:
        task = automation_runner.get_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="Automation task not found")
        
        return task.to_dict()
        
    except Exception as e:
        logger.error(f"Error getting automation task: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/tasks")
async def get_all_automation_tasks(
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Get all automation tasks"""
    try:
        tasks = automation_runner.get_all_tasks()
        return {
            "status": "success",
            "tasks": tasks,
            "total": len(tasks)
        }
        
    except Exception as e:
        logger.error(f"Error getting automation tasks: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.put("/task/{task_id}")
async def update_automation_task(
    task_id: str,
    request: UpdateAutomationRequest,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Update an automation task"""
    try:
        task = automation_runner.get_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="Automation task not found")
        
        # Update fields if provided
        if request.enabled is not None:
            if request.enabled:
                automation_runner.enable_task(task_id)
            else:
                automation_runner.disable_task(task_id)
        
        if request.schedule:
            task.schedule = request.schedule
            task.next_run = automation_runner._calculate_next_run(request.schedule)
        
        if request.prompt:
            task.prompt = request.prompt
        
        return {
            "status": "success",
            "message": "Automation task updated",
            "task": task.to_dict()
        }
        
    except Exception as e:
        logger.error(f"Error updating automation task: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/task/{task_id}")
async def delete_automation_task(
    task_id: str,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Delete an automation task"""
    try:
        success = automation_runner.remove_task(task_id)
        if not success:
            raise HTTPException(status_code=404, detail="Automation task not found")
        
        return {
            "status": "success",
            "message": "Automation task deleted"
        }
        
    except Exception as e:
        logger.error(f"Error deleting automation task: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/task/{task_id}/enable")
async def enable_automation_task(
    task_id: str,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Enable an automation task"""
    try:
        success = automation_runner.enable_task(task_id)
        if not success:
            raise HTTPException(status_code=404, detail="Automation task not found")
        
        return {
            "status": "success",
            "message": "Automation task enabled"
        }
        
    except Exception as e:
        logger.error(f"Error enabling automation task: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/task/{task_id}/disable")
async def disable_automation_task(
    task_id: str,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Disable an automation task"""
    try:
        success = automation_runner.disable_task(task_id)
        if not success:
            raise HTTPException(status_code=404, detail="Automation task not found")
        
        return {
            "status": "success",
            "message": "Automation task disabled"
        }
        
    except Exception as e:
        logger.error(f"Error disabling automation task: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/task/{task_id}/run-now")
async def run_automation_task_now(
    task_id: str,
    auth_context: Dict[str, Any] = Depends(get_auth_context)
):
    """Run an automation task immediately"""
    try:
        task = automation_runner.get_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="Automation task not found")
        
        # Execute the task immediately
        await automation_runner._execute_task(task)
        
        return {
            "status": "success",
            "message": "Automation task executed",
            "task": task.to_dict()
        }
        
    except Exception as e:
        logger.error(f"Error running automation task: {e}")
        raise HTTPException(status_code=500, detail=str(e)) 