import asyncio
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime
from models.automation_spec import AutomationSpec, AutomationAction, AutomationExecution
from automations.queue_manager import AutomationJob

logger = logging.getLogger(__name__)


class AutomationExecutor:
    """Executes automation specifications"""
    
    def __init__(self):
        self.tool_registry = {
            "email": self._execute_email_tool,
            "slack": self._execute_slack_tool,
            "webhook": self._execute_webhook_tool,
            "data_transform": self._execute_data_transform_tool,
            "file_operation": self._execute_file_operation_tool,
            "database_query": self._execute_database_query_tool,
            "api_call": self._execute_api_call_tool,
            "schedule_task": self._execute_schedule_task_tool,
            "conditional_logic": self._execute_conditional_logic_tool,
            "loop": self._execute_loop_tool,
            "wait": self._execute_wait_tool
        }
    
    async def execute_automation(self, job: AutomationJob) -> Dict[str, Any]:
        """Execute an automation job"""
        try:
            # Get automation spec (in production, fetch from database)
            automation_spec = await self._get_automation_spec(job.automation_id)
            if not automation_spec:
                raise ValueError(f"Automation {job.automation_id} not found")
            
            # Create execution context
            execution_context = {
                "job_id": job.id,
                "execution_id": job.execution_id,
                "automation_id": job.automation_id,
                "variables": automation_spec.data,
                "started_at": datetime.utcnow(),
                "results": []
            }
            
            logger.info(f"Starting execution of automation {job.automation_id}")
            
            # Execute actions in sequence
            for i, action in enumerate(automation_spec.actions):
                try:
                    logger.info(f"Executing action {i+1}/{len(automation_spec.actions)}: {action.tool}")
                    
                    # Check condition if specified
                    if action.condition and not await self._evaluate_condition(action.condition, execution_context):
                        logger.info(f"Skipping action {i+1} due to condition: {action.condition}")
                        continue
                    
                    # Execute action with retries
                    result = await self._execute_action_with_retries(action, execution_context)
                    
                    # Store result
                    execution_context["results"].append({
                        "action_index": i,
                        "tool": action.tool,
                        "status": "success",
                        "result": result,
                        "timestamp": datetime.utcnow().isoformat()
                    })
                    
                    logger.info(f"Action {i+1} completed successfully")
                    
                except Exception as e:
                    logger.error(f"Action {i+1} failed: {e}")
                    
                    # Store error result
                    execution_context["results"].append({
                        "action_index": i,
                        "tool": action.tool,
                        "status": "failed",
                        "error": str(e),
                        "timestamp": datetime.utcnow().isoformat()
                    })
                    
                    # Check if we should continue or stop
                    if not automation_spec.run_policy.continue_on_error:
                        raise e
            
            # Calculate execution time
            execution_time = (datetime.utcnow() - execution_context["started_at"]).total_seconds()
            
            logger.info(f"Automation {job.automation_id} completed in {execution_time:.2f}s")
            
            return {
                "status": "success",
                "execution_id": job.execution_id,
                "automation_id": job.automation_id,
                "execution_time": execution_time,
                "results": execution_context["results"],
                "completed_at": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Automation execution failed: {e}")
            raise
    
    async def _get_automation_spec(self, automation_id: str) -> Optional[AutomationSpec]:
        """Get automation specification (placeholder - implement database lookup)"""
        # This is a placeholder - in production, fetch from database
        # For now, return None to trigger the fallback behavior
        return None
    
    async def _execute_action_with_retries(
        self, 
        action: AutomationAction, 
        context: Dict[str, Any]
    ) -> Any:
        """Execute action with retry logic"""
        last_error = None
        
        for attempt in range(action.retry.max_attempts):
            try:
                return await self._execute_single_action(action, context)
            except Exception as e:
                last_error = e
                
                if attempt < action.retry.max_attempts - 1:
                    # Calculate backoff delay
                    if action.retry.exponential_backoff:
                        delay = action.retry.backoff_seconds * (2 ** attempt)
                    else:
                        delay = action.retry.backoff_seconds
                    
                    logger.warning(f"Action {action.tool} failed (attempt {attempt + 1}), retrying in {delay}s: {e}")
                    await asyncio.sleep(delay)
                else:
                    logger.error(f"Action {action.tool} failed after {action.retry.max_attempts} attempts")
        
        raise last_error
    
    async def _execute_single_action(self, action: AutomationAction, context: Dict[str, Any]) -> Any:
        """Execute a single action"""
        # Apply input mappings
        mapped_inputs = await self._apply_input_mappings(action.inputs, action.mappings, context)
        
        # Get tool executor
        tool_executor = self.tool_registry.get(action.tool)
        if not tool_executor:
            raise ValueError(f"Unknown tool: {action.tool}")
        
        # Execute with timeout
        try:
            result = await asyncio.wait_for(
                tool_executor(mapped_inputs, context),
                timeout=action.timeout_seconds
            )
            return result
        except asyncio.TimeoutError:
            raise TimeoutError(f"Action {action.tool} timed out after {action.timeout_seconds}s")
    
    async def _apply_input_mappings(
        self, 
        inputs: Dict[str, Any], 
        mappings: List, 
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Apply input mappings to transform inputs"""
        mapped_inputs = inputs.copy()
        
        for mapping in mappings:
            source_value = await self._resolve_variable(mapping.source, context)
            mapped_inputs[mapping.target] = source_value
        
        return mapped_inputs
    
    async def _resolve_variable(self, variable_path: str, context: Dict[str, Any]) -> Any:
        """Resolve a variable path to its value"""
        if variable_path.startswith("var."):
            # Variable reference
            var_name = variable_path[4:]  # Remove "var." prefix
            return context.get("variables", {}).get(var_name)
        elif variable_path.startswith("result."):
            # Result reference
            parts = variable_path.split(".")
            if len(parts) >= 3:
                action_index = int(parts[1])
                field = parts[2]
                
                # Find result by action index
                for result in context.get("results", []):
                    if result.get("action_index") == action_index:
                        return result.get("result", {}).get(field)
        elif variable_path.startswith("context."):
            # Context reference
            field = variable_path[8:]  # Remove "context." prefix
            return context.get(field)
        
        # Return as literal value
        return variable_path
    
    async def _evaluate_condition(self, condition: str, context: Dict[str, Any]) -> bool:
        """Evaluate a condition expression"""
        try:
            # Simple condition evaluation (in production, use a proper expression evaluator)
            # For now, just check if the condition resolves to a truthy value
            value = await self._resolve_variable(condition, context)
            return bool(value)
        except Exception as e:
            logger.error(f"Error evaluating condition '{condition}': {e}")
            return False
    
    # === TOOL EXECUTORS ===
    
    async def _execute_email_tool(self, inputs: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute email tool"""
        # Placeholder implementation
        await asyncio.sleep(0.5)  # Simulate processing
        
        return {
            "tool": "email",
            "status": "sent",
            "recipient": inputs.get("to"),
            "subject": inputs.get("subject"),
            "message_id": f"msg_{datetime.utcnow().timestamp()}"
        }
    
    async def _execute_slack_tool(self, inputs: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute Slack tool"""
        await asyncio.sleep(0.3)
        
        return {
            "tool": "slack",
            "status": "sent",
            "channel": inputs.get("channel"),
            "message": inputs.get("message"),
            "timestamp": datetime.utcnow().isoformat()
        }
    
    async def _execute_webhook_tool(self, inputs: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute webhook tool"""
        import httpx
        
        url = inputs.get("url")
        method = inputs.get("method", "POST")
        headers = inputs.get("headers", {})
        data = inputs.get("data", {})
        
        async with httpx.AsyncClient() as client:
            response = await client.request(
                method=method,
                url=url,
                headers=headers,
                json=data,
                timeout=30
            )
        
        return {
            "tool": "webhook",
            "status": "sent",
            "url": url,
            "method": method,
            "status_code": response.status_code,
            "response": response.text[:1000]  # Limit response size
        }
    
    async def _execute_data_transform_tool(self, inputs: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute data transformation tool"""
        await asyncio.sleep(0.2)
        
        data = inputs.get("data", {})
        transform_type = inputs.get("transform_type", "copy")
        
        if transform_type == "copy":
            result = data.copy()
        elif transform_type == "filter":
            filter_key = inputs.get("filter_key")
            filter_value = inputs.get("filter_value")
            if isinstance(data, dict):
                result = {k: v for k, v in data.items() if v == filter_value}
            else:
                result = data
        else:
            result = data
        
        return {
            "tool": "data_transform",
            "status": "completed",
            "transform_type": transform_type,
            "input_size": len(str(data)),
            "output_size": len(str(result)),
            "result": result
        }
    
    async def _execute_file_operation_tool(self, inputs: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute file operation tool"""
        await asyncio.sleep(0.4)
        
        operation = inputs.get("operation", "read")
        file_path = inputs.get("file_path", "/tmp/automation_file.txt")
        
        return {
            "tool": "file_operation",
            "status": "completed",
            "operation": operation,
            "file_path": file_path,
            "timestamp": datetime.utcnow().isoformat()
        }
    
    async def _execute_database_query_tool(self, inputs: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute database query tool"""
        await asyncio.sleep(0.6)
        
        query = inputs.get("query", "SELECT 1")
        database = inputs.get("database", "default")
        
        return {
            "tool": "database_query",
            "status": "completed",
            "database": database,
            "query": query,
            "rows_affected": 1,
            "timestamp": datetime.utcnow().isoformat()
        }
    
    async def _execute_api_call_tool(self, inputs: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute API call tool"""
        import httpx
        
        url = inputs.get("url")
        method = inputs.get("method", "GET")
        headers = inputs.get("headers", {})
        params = inputs.get("params", {})
        
        async with httpx.AsyncClient() as client:
            response = await client.request(
                method=method,
                url=url,
                headers=headers,
                params=params,
                timeout=30
            )
        
        return {
            "tool": "api_call",
            "status": "completed",
            "url": url,
            "method": method,
            "status_code": response.status_code,
            "response_size": len(response.content),
            "timestamp": datetime.utcnow().isoformat()
        }
    
    async def _execute_schedule_task_tool(self, inputs: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute schedule task tool"""
        await asyncio.sleep(0.3)
        
        task_name = inputs.get("task_name", "scheduled_task")
        schedule = inputs.get("schedule", "0 0 * * *")
        
        return {
            "tool": "schedule_task",
            "status": "scheduled",
            "task_name": task_name,
            "schedule": schedule,
            "timestamp": datetime.utcnow().isoformat()
        }
    
    async def _execute_conditional_logic_tool(self, inputs: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute conditional logic tool"""
        await asyncio.sleep(0.1)
        
        condition = inputs.get("condition", "true")
        true_action = inputs.get("true_action", "continue")
        false_action = inputs.get("false_action", "skip")
        
        # Simple condition evaluation
        condition_result = await self._evaluate_condition(condition, context)
        
        return {
            "tool": "conditional_logic",
            "status": "completed",
            "condition": condition,
            "result": condition_result,
            "action_taken": true_action if condition_result else false_action,
            "timestamp": datetime.utcnow().isoformat()
        }
    
    async def _execute_loop_tool(self, inputs: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute loop tool"""
        await asyncio.sleep(0.2)
        
        loop_type = inputs.get("loop_type", "for")
        iterations = inputs.get("iterations", 1)
        condition = inputs.get("condition")
        
        return {
            "tool": "loop",
            "status": "completed",
            "loop_type": loop_type,
            "iterations": iterations,
            "condition": condition,
            "timestamp": datetime.utcnow().isoformat()
        }
    
    async def _execute_wait_tool(self, inputs: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute wait tool"""
        wait_seconds = inputs.get("wait_seconds", 1)
        wait_condition = inputs.get("wait_condition")
        
        if wait_condition:
            # Wait for condition to be true
            max_wait = inputs.get("max_wait_seconds", 300)
            start_time = datetime.utcnow()
            
            while (datetime.utcnow() - start_time).total_seconds() < max_wait:
                if await self._evaluate_condition(wait_condition, context):
                    break
                await asyncio.sleep(1)
        else:
            # Simple time-based wait
            await asyncio.sleep(wait_seconds)
        
        return {
            "tool": "wait",
            "status": "completed",
            "wait_seconds": wait_seconds,
            "wait_condition": wait_condition,
            "timestamp": datetime.utcnow().isoformat()
        }
