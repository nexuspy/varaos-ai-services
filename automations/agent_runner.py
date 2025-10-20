import asyncio
import logging
import time
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime, timedelta
import json
from shared.cache import cache_manager
from agents.gemini2_5_agent import Gemini25Agent
from langchain_chains.gemini_chain import GeminiLangChainAgent

logger = logging.getLogger(__name__)

class AutomationTask:
    """Represents an automation task"""
    
    def __init__(self, task_id: str, task_type: str, schedule: str, prompt: str, user_id: str):
        self.task_id = task_id
        self.task_type = task_type
        self.schedule = schedule
        self.prompt = prompt
        self.user_id = user_id
        self.last_run = None
        self.next_run = None
        self.enabled = True
        self.created_at = datetime.now()
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "task_type": self.task_type,
            "schedule": self.schedule,
            "prompt": self.prompt,
            "user_id": self.user_id,
            "last_run": self.last_run.isoformat() if self.last_run else None,
            "next_run": self.next_run.isoformat() if self.next_run else None,
            "enabled": self.enabled,
            "created_at": self.created_at.isoformat()
        }

class AgentRunner:
    """Background agent runner for automations"""
    
    def __init__(self):
        self.tasks: Dict[str, AutomationTask] = {}
        self.running = False
        self.agents_available = False
        
        # Initialize agents
        try:
            self.gemini_agent = Gemini25Agent()
            self.langchain_agent = GeminiLangChainAgent()
            self.agents_available = True
            logger.info("AI agents initialized for automation runner")
        except Exception as e:
            logger.error(f"Failed to initialize agents for automation: {e}")
            self.agents_available = False
    
    async def start(self):
        """Start the automation runner"""
        if not self.agents_available:
            logger.error("Cannot start automation runner - agents not available")
            return
        
        self.running = True
        logger.info("Automation runner started")
        
        # Start background task
        asyncio.create_task(self._run_automation_loop())
    
    async def stop(self):
        """Stop the automation runner"""
        self.running = False
        logger.info("Automation runner stopped")
    
    async def _run_automation_loop(self):
        """Main automation loop"""
        while self.running:
            try:
                await self._process_scheduled_tasks()
                await asyncio.sleep(60)  # Check every minute
            except Exception as e:
                logger.error(f"Error in automation loop: {e}")
                await asyncio.sleep(60)
    
    async def _process_scheduled_tasks(self):
        """Process tasks that are due to run"""
        current_time = datetime.now()
        
        for task in self.tasks.values():
            if not task.enabled:
                continue
            
            if task.next_run and current_time >= task.next_run:
                await self._execute_task(task)
    
    async def _execute_task(self, task: AutomationTask):
        """Execute a specific automation task"""
        try:
            logger.info(f"Executing automation task: {task.task_id}")
            
            # Execute based on task type
            if task.task_type == "gemini":
                result = await self.gemini_agent.generate_response(task.prompt)
            elif task.task_type == "langchain":
                result = await self.langchain_agent.process_message(task.prompt, task.user_id)
            else:
                logger.warning(f"Unknown task type: {task.task_type}")
                return
            
            # Update task execution time
            task.last_run = datetime.now()
            task.next_run = self._calculate_next_run(task.schedule)
            
            # Cache the result
            cache_manager.cache_conversation(
                task.user_id,
                f"auto_{task.task_id}",
                {
                    "prompt": task.prompt,
                    "response": result.get("response", ""),
                    "timestamp": task.last_run.timestamp(),
                    "automation": True,
                    "task_type": task.task_type
                }
            )
            
            # Log success
            logger.info(f"Automation task {task.task_id} completed successfully")
            
        except Exception as e:
            logger.error(f"Error executing automation task {task.task_id}: {e}")
            task.last_run = datetime.now()
    
    def _calculate_next_run(self, schedule: str) -> datetime:
        """Calculate next run time based on schedule"""
        current_time = datetime.now()
        
        if schedule == "hourly":
            return current_time + timedelta(hours=1)
        elif schedule == "daily":
            return current_time + timedelta(days=1)
        elif schedule == "weekly":
            return current_time + timedelta(weeks=1)
        elif schedule.startswith("every_"):
            # Parse "every_X_hours" or "every_X_days"
            parts = schedule.split("_")
            if len(parts) == 3:
                try:
                    amount = int(parts[1])
                    unit = parts[2]
                    if unit == "hours":
                        return current_time + timedelta(hours=amount)
                    elif unit == "days":
                        return current_time + timedelta(days=amount)
                except ValueError:
                    pass
        
        # Default to daily
        return current_time + timedelta(days=1)
    
    def add_task(self, task: AutomationTask) -> bool:
        """Add a new automation task"""
        try:
            # Calculate next run time
            task.next_run = self._calculate_next_run(task.schedule)
            
            # Store in cache for persistence
            cache_manager.cache_conversation(
                "system",
                f"automation_task_{task.task_id}",
                task.to_dict()
            )
            
            self.tasks[task.task_id] = task
            logger.info(f"Added automation task: {task.task_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error adding automation task: {e}")
            return False
    
    def remove_task(self, task_id: str) -> bool:
        """Remove an automation task"""
        try:
            if task_id in self.tasks:
                del self.tasks[task_id]
                
                # Remove from cache
                cache_manager.cache_conversation(
                    "system",
                    f"automation_task_{task_id}",
                    None
                )
                
                logger.info(f"Removed automation task: {task_id}")
                return True
            return False
            
        except Exception as e:
            logger.error(f"Error removing automation task: {e}")
            return False
    
    def get_task(self, task_id: str) -> Optional[AutomationTask]:
        """Get a specific automation task"""
        return self.tasks.get(task_id)
    
    def get_all_tasks(self) -> List[Dict[str, Any]]:
        """Get all automation tasks"""
        return [task.to_dict() for task in self.tasks.values()]
    
    def enable_task(self, task_id: str) -> bool:
        """Enable an automation task"""
        task = self.tasks.get(task_id)
        if task:
            task.enabled = True
            return True
        return False
    
    def disable_task(self, task_id: str) -> bool:
        """Disable an automation task"""
        task = self.tasks.get(task_id)
        if task:
            task.enabled = False
            return True
        return False

# Global automation runner instance
automation_runner = AgentRunner() 