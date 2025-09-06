import asyncio
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from croniter import croniter
import json
from models.automation_spec import AutomationSpec, TriggerType, TriggerConfig
from automations.queue_manager import queue_manager, AutomationJob, JobPriority

logger = logging.getLogger(__name__)


class AutomationScheduler:
    """Scheduler for automation triggers"""
    
    def __init__(self):
        self.running = False
        self.scheduled_automations: Dict[str, Dict[str, Any]] = {}
        self.scheduler_task: Optional[asyncio.Task] = None
        self.check_interval = 60  # Check every minute
    
    async def start(self):
        """Start the scheduler"""
        if self.running:
            logger.warning("Scheduler is already running")
            return
        
        self.running = True
        self.scheduler_task = asyncio.create_task(self._scheduler_loop())
        logger.info("Automation scheduler started")
    
    async def stop(self):
        """Stop the scheduler"""
        if not self.running:
            return
        
        self.running = False
        
        if self.scheduler_task:
            self.scheduler_task.cancel()
            try:
                await self.scheduler_task
            except asyncio.CancelledError:
                pass
        
        logger.info("Automation scheduler stopped")
    
    async def schedule_automation(self, automation: AutomationSpec) -> bool:
        """Schedule an automation for execution"""
        try:
            if automation.trigger_type == TriggerType.MANUAL:
                logger.info(f"Automation {automation.id} is manual trigger - no scheduling needed")
                return True
            
            elif automation.trigger_type == TriggerType.SCHEDULE:
                return await self._schedule_cron_automation(automation)
            
            elif automation.trigger_type == TriggerType.EVENT:
                return await self._register_event_automation(automation)
            
            else:
                logger.error(f"Unknown trigger type: {automation.trigger_type}")
                return False
                
        except Exception as e:
            logger.error(f"Error scheduling automation {automation.id}: {e}")
            return False
    
    async def unschedule_automation(self, automation_id: str) -> bool:
        """Remove automation from scheduling"""
        try:
            if automation_id in self.scheduled_automations:
                del self.scheduled_automations[automation_id]
                logger.info(f"Unscheduled automation {automation_id}")
                return True
            else:
                logger.warning(f"Automation {automation_id} was not scheduled")
                return False
                
        except Exception as e:
            logger.error(f"Error unscheduling automation {automation_id}: {e}")
            return False
    
    async def _schedule_cron_automation(self, automation: AutomationSpec) -> bool:
        """Schedule a cron-based automation"""
        try:
            cron_expr = automation.trigger_config.cron
            if not cron_expr:
                logger.error(f"No cron expression for automation {automation.id}")
                return False
            
            # Validate cron expression
            try:
                croniter(cron_expr, datetime.utcnow())
            except Exception as e:
                logger.error(f"Invalid cron expression '{cron_expr}' for automation {automation.id}: {e}")
                return False
            
            # Calculate next run time
            next_run = self._calculate_next_cron_run(cron_expr, automation.trigger_config.timezone)
            
            schedule_info = {
                "automation_id": automation.id,
                "trigger_type": TriggerType.SCHEDULE.value,
                "cron_expression": cron_expr,
                "timezone": automation.trigger_config.timezone,
                "next_run": next_run.isoformat(),
                "automation": automation.dict(),
                "enabled": automation.enabled
            }
            
            self.scheduled_automations[automation.id] = schedule_info
            
            logger.info(f"Scheduled automation {automation.id} with cron '{cron_expr}', next run: {next_run}")
            return True
            
        except Exception as e:
            logger.error(f"Error scheduling cron automation {automation.id}: {e}")
            return False
    
    async def _register_event_automation(self, automation: AutomationSpec) -> bool:
        """Register an event-based automation"""
        try:
            webhook_url = automation.trigger_config.webhook_url
            filters = automation.trigger_config.filters
            
            if not webhook_url and not filters:
                logger.error(f"No webhook URL or filters for event automation {automation.id}")
                return False
            
            schedule_info = {
                "automation_id": automation.id,
                "trigger_type": TriggerType.EVENT.value,
                "webhook_url": webhook_url,
                "filters": filters,
                "automation": automation.dict(),
                "enabled": automation.enabled
            }
            
            self.scheduled_automations[automation.id] = schedule_info
            
            logger.info(f"Registered event automation {automation.id}")
            return True
            
        except Exception as e:
            logger.error(f"Error registering event automation {automation.id}: {e}")
            return False
    
    async def _scheduler_loop(self):
        """Main scheduler loop"""
        logger.info("Scheduler loop started")
        
        while self.running:
            try:
                await self._check_scheduled_automations()
                await asyncio.sleep(self.check_interval)
                
            except asyncio.CancelledError:
                logger.info("Scheduler loop cancelled")
                break
            except Exception as e:
                logger.error(f"Error in scheduler loop: {e}")
                await asyncio.sleep(self.check_interval)
        
        logger.info("Scheduler loop stopped")
    
    async def _check_scheduled_automations(self):
        """Check for automations that need to be triggered"""
        current_time = datetime.utcnow()
        
        for automation_id, schedule_info in self.scheduled_automations.items():
            try:
                if not schedule_info.get("enabled", True):
                    continue
                
                trigger_type = schedule_info["trigger_type"]
                
                if trigger_type == TriggerType.SCHEDULE.value:
                    await self._check_cron_automation(automation_id, schedule_info, current_time)
                
                elif trigger_type == TriggerType.EVENT.value:
                    # Event automations are triggered by external webhooks
                    # No need to check them here
                    pass
                
            except Exception as e:
                logger.error(f"Error checking automation {automation_id}: {e}")
    
    async def _check_cron_automation(self, automation_id: str, schedule_info: Dict[str, Any], current_time: datetime):
        """Check if a cron automation should be triggered"""
        try:
            next_run_str = schedule_info.get("next_run")
            if not next_run_str:
                return
            
            next_run = datetime.fromisoformat(next_run_str)
            
            # Check if it's time to run
            if current_time >= next_run:
                logger.info(f"Triggering scheduled automation {automation_id}")
                
                # Create and enqueue job
                await self._trigger_automation(automation_id, schedule_info)
                
                # Calculate next run time
                cron_expr = schedule_info["cron_expression"]
                timezone = schedule_info.get("timezone", "UTC")
                next_run = self._calculate_next_cron_run(cron_expr, timezone)
                
                # Update schedule info
                schedule_info["next_run"] = next_run.isoformat()
                
                logger.info(f"Next run for automation {automation_id}: {next_run}")
                
        except Exception as e:
            logger.error(f"Error checking cron automation {automation_id}: {e}")
    
    async def _trigger_automation(self, automation_id: str, schedule_info: Dict[str, Any]):
        """Trigger an automation by creating a job"""
        try:
            automation_data = schedule_info["automation"]
            
            # Create execution job
            job = AutomationJob(
                id=f"{automation_id}_{datetime.utcnow().timestamp()}",
                automation_id=automation_id,
                execution_id=f"exec_{datetime.utcnow().timestamp()}",
                priority=JobPriority.NORMAL,
                created_at=datetime.utcnow()
            )
            
            # Enqueue job
            await queue_manager.enqueue_job(job, JobPriority.NORMAL)
            
            logger.info(f"Enqueued job for automation {automation_id}")
            
        except Exception as e:
            logger.error(f"Error triggering automation {automation_id}: {e}")
    
    def _calculate_next_cron_run(self, cron_expr: str, timezone: str = "UTC") -> datetime:
        """Calculate next run time for cron expression"""
        try:
            # Use croniter to calculate next run
            cron = croniter(cron_expr, datetime.utcnow())
            next_run = cron.get_next(datetime)
            
            return next_run
            
        except Exception as e:
            logger.error(f"Error calculating next cron run for '{cron_expr}': {e}")
            # Fallback to 1 hour from now
            return datetime.utcnow() + timedelta(hours=1)
    
    async def handle_webhook_event(self, webhook_url: str, event_data: Dict[str, Any]) -> List[str]:
        """Handle incoming webhook events"""
        triggered_automations = []
        
        try:
            # Find automations that match this webhook
            for automation_id, schedule_info in self.scheduled_automations.items():
                if schedule_info.get("trigger_type") != TriggerType.EVENT.value:
                    continue
                
                if not schedule_info.get("enabled", True):
                    continue
                
                # Check if webhook URL matches
                if schedule_info.get("webhook_url") == webhook_url:
                    # Check filters if any
                    filters = schedule_info.get("filters", {})
                    if self._event_matches_filters(event_data, filters):
                        logger.info(f"Webhook event matches automation {automation_id}")
                        
                        # Trigger automation
                        await self._trigger_automation(automation_id, schedule_info)
                        triggered_automations.append(automation_id)
            
            return triggered_automations
            
        except Exception as e:
            logger.error(f"Error handling webhook event: {e}")
            return []
    
    def _event_matches_filters(self, event_data: Dict[str, Any], filters: Dict[str, Any]) -> bool:
        """Check if event data matches the specified filters"""
        try:
            if not filters:
                return True  # No filters means match all
            
            for filter_key, filter_value in filters.items():
                # Simple key-value matching
                if filter_key not in event_data:
                    return False
                
                if event_data[filter_key] != filter_value:
                    return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error checking event filters: {e}")
            return False
    
    async def get_scheduled_automations(self) -> Dict[str, Any]:
        """Get information about scheduled automations"""
        return {
            "total_scheduled": len(self.scheduled_automations),
            "automations": {
                automation_id: {
                    "automation_id": automation_id,
                    "trigger_type": schedule_info["trigger_type"],
                    "next_run": schedule_info.get("next_run"),
                    "enabled": schedule_info.get("enabled", True),
                    "cron_expression": schedule_info.get("cron_expression"),
                    "webhook_url": schedule_info.get("webhook_url")
                }
                for automation_id, schedule_info in self.scheduled_automations.items()
            }
        }
    
    async def update_automation_schedule(self, automation: AutomationSpec) -> bool:
        """Update an existing automation schedule"""
        try:
            # Remove existing schedule
            await self.unschedule_automation(automation.id)
            
            # Add new schedule
            return await self.schedule_automation(automation)
            
        except Exception as e:
            logger.error(f"Error updating automation schedule {automation.id}: {e}")
            return False


# Global scheduler instance
automation_scheduler = AutomationScheduler()
