import google.generativeai as genai
from typing import Dict, Any, Optional, List, AsyncGenerator
import json
import logging
import uuid
from datetime import datetime
from config import config
from models.automation_spec import (
    AutomationSpec, 
    AutomationAction, 
    TriggerType, 
    TriggerConfig,
    NotificationConfig,
    NotificationChannel,
    NotificationEvent,
    ActionMapping,
    RetryConfig,
    RunPolicy
)

logger = logging.getLogger(__name__)


class AutomationBuilderAgent:
    """Agent for building automation specifications from natural language prompts"""
    
    def __init__(self):
        self.api_key = config.GOOGLE_API_KEY
        if not self.api_key:
            raise ValueError("GOOGLE_API_KEY not configured")
        
        genai.configure(api_key=self.api_key)
        self.model = genai.GenerativeModel('gemini-2.0-flash-exp')
        
        # Available tools and their descriptions
        self.available_tools = {
            "email": "Send email notifications",
            "slack": "Send Slack messages",
            "webhook": "Make HTTP requests to webhooks",
            "data_transform": "Transform and process data",
            "file_operation": "Read, write, or manipulate files",
            "database_query": "Query databases",
            "api_call": "Make API calls to external services",
            "schedule_task": "Schedule other tasks",
            "conditional_logic": "Execute conditional logic",
            "loop": "Execute actions in loops",
            "wait": "Wait for specified time or conditions"
        }
    
    async def build_automation_from_prompt(
        self, 
        prompt: str, 
        context: Optional[Dict[str, Any]] = None,
        stream: bool = False
    ):
        """
        Build automation specification from natural language prompt
        
        Args:
            prompt: Natural language description of desired automation
            context: Additional context (user preferences, existing automations, etc.)
            stream: Whether to stream the building process
            
        Returns:
            Dict containing automation spec and metadata, or AsyncGenerator for streaming
        """
        try:
            if stream:
                return self._build_with_streaming(prompt, context)
            else:
                return await self._build_direct(prompt, context)
        except Exception as e:
            logger.error(f"Error building automation: {e}")
            return {
                "status": "error",
                "error": str(e),
                "automation_spec": None
            }
    
    async def _build_direct(self, prompt: str, context: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Build automation specification directly without streaming"""
        
        # Step 1: Plan the automation
        plan = await self._create_plan(prompt, context)
        
        # Step 2: Generate the automation spec
        spec = await self._generate_spec_from_plan(plan, prompt, context)
        
        # Step 3: Validate the spec
        validation_result = await self._validate_spec(spec)
        
        return {
            "status": "success",
            "automation_spec": spec,
            "plan": plan,
            "validation": validation_result,
            "draft_id": str(uuid.uuid4())
        }
    
    async def _build_with_streaming(
        self, 
        prompt: str, 
        context: Optional[Dict[str, Any]]
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Build automation specification with streaming updates"""
        
        # Stream planning phase
        yield {
            "type": "status",
            "message": "Planning automation structure...",
            "phase": "planning"
        }
        
        plan = await self._create_plan(prompt, context)
        yield {
            "type": "plan",
            "plan": plan,
            "phase": "planning_complete"
        }
        
        # Stream spec generation
        yield {
            "type": "status",
            "message": "Generating automation specification...",
            "phase": "generating"
        }
        
        spec = await self._generate_spec_from_plan(plan, prompt, context)
        yield {
            "type": "spec_draft",
            "spec": spec,
            "phase": "generation_complete"
        }
        
        # Stream validation
        yield {
            "type": "status",
            "message": "Validating automation specification...",
            "phase": "validating"
        }
        
        validation_result = await self._validate_spec(spec)
        yield {
            "type": "validation",
            "validation": validation_result,
            "phase": "validation_complete"
        }
        
        # Final result
        yield {
            "type": "complete",
            "automation_spec": spec,
            "plan": plan,
            "validation": validation_result,
            "draft_id": str(uuid.uuid4()),
            "phase": "complete"
        }
    
    async def _create_plan(self, prompt: str, context: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Create a structured plan for the automation"""
        
        planning_prompt = f"""
You are an automation planning expert. Analyze the following user request and create a structured plan for building an automation.

User Request: {prompt}

Context: {json.dumps(context or {}, indent=2)}

Available Tools: {json.dumps(self.available_tools, indent=2)}

Create a detailed plan that includes:
1. Automation purpose and goals
2. Trigger type (manual, schedule, or event)
3. Sequence of actions needed
4. Data requirements and variables
5. Notification preferences
6. Error handling strategy

Respond with a JSON object containing:
- purpose: Clear description of what the automation does
- trigger_analysis: Analysis of how the automation should be triggered
- action_sequence: Ordered list of actions with tool recommendations
- data_requirements: Variables and data needed
- notification_needs: What notifications are needed
- error_handling: How errors should be handled
- complexity_score: 1-10 rating of automation complexity
"""
        
        try:
            response = self.model.generate_content(planning_prompt)
            plan_text = response.text
            
            # Extract JSON from response
            if "```json" in plan_text:
                json_start = plan_text.find("```json") + 7
                json_end = plan_text.find("```", json_start)
                plan_json = plan_text[json_start:json_end].strip()
            else:
                # Try to find JSON object in the response
                start_idx = plan_text.find('{')
                end_idx = plan_text.rfind('}') + 1
                plan_json = plan_text[start_idx:end_idx]
            
            plan = json.loads(plan_json)
            return plan
            
        except Exception as e:
            logger.error(f"Error creating plan: {e}")
            # Return a basic plan structure
            return {
                "purpose": f"Automation based on: {prompt}",
                "trigger_analysis": {"type": "manual", "reasoning": "Default to manual trigger"},
                "action_sequence": [{"tool": "api_call", "description": "Execute API call"}],
                "data_requirements": [],
                "notification_needs": {"channels": ["email"], "events": ["success", "failure"]},
                "error_handling": {"retry": True, "notify_on_failure": True},
                "complexity_score": 5
            }
    
    async def _generate_spec_from_plan(
        self, 
        plan: Dict[str, Any], 
        original_prompt: str,
        context: Optional[Dict[str, Any]]
    ) -> AutomationSpec:
        """Generate AutomationSpec from the plan"""
        
        spec_prompt = f"""
You are an automation specification generator. Create a complete AutomationSpec JSON object based on the following plan and original request.

Original Request: {original_prompt}
Plan: {json.dumps(plan, indent=2)}
Context: {json.dumps(context or {}, indent=2)}

Generate a complete AutomationSpec with these requirements:
1. Use proper trigger_type and trigger_config based on trigger_analysis (NOT a "trigger" field)
2. Create actions based on action_sequence using appropriate tools
3. Include proper data variables and mappings
4. Set up notifications based on notification_needs
5. Configure retry and error handling
6. Use realistic timeouts and rate limits

Required fields structure:
{{
  "name": "string",
  "description": "string", 
  "trigger_type": "manual" | "schedule" | "event",
  "trigger_config": {{
    "cron": "0 9 * * *" (for schedule triggers),
    "webhook_url": "https://example.com/webhook" (for event triggers),
    "filters": {{}} (for event triggers),
    "timezone": "UTC"
  }},
  "actions": [
    {{
      "tool": "email" | "slack" | "webhook" | "api_call" | "database_query" | "data_transform" | "file_operation" | "schedule_task" | "conditional_logic" | "loop" | "wait",
      "inputs": {{}},
      "timeout_seconds": 300,
      "retry": {{
        "max_attempts": 3,
        "backoff_seconds": 60,
        "exponential_backoff": true
      }}
    }}
  ],
  "notifications": {{
    "channels": ["email", "slack"],
    "events": ["success", "failure", "start", "complete"]
  }},
  "run_policy": {{
    "max_concurrency": 1,
    "rate_limit_per_minute": 10,
    "timeout_seconds": 1800
  }}
}}

Available Tools: {json.dumps(self.available_tools, indent=2)}

Respond with ONLY a valid JSON object that matches this exact structure.
"""
        
        try:
            response = self.model.generate_content(spec_prompt)
            spec_text = response.text
            
            # Extract JSON from response
            if "```json" in spec_text:
                json_start = spec_text.find("```json") + 7
                json_end = spec_text.find("```", json_start)
                spec_json = spec_text[json_start:json_end].strip()
            else:
                # Try to find JSON object in the response
                start_idx = spec_text.find('{')
                end_idx = spec_text.rfind('}') + 1
                spec_json = spec_text[start_idx:end_idx]
            
            spec_data = json.loads(spec_json)
            
            # Normalize actions so they always pass Pydantic validation
            for action in spec_data.get("actions", []):
                # Ensure tool is always a string
                if not action.get("tool"):
                    action["tool"] = "noop"

                # Ensure retry config exists and is valid
                retry = action.get("retry") or {}
                if retry.get("max_attempts", 1) < 1:
                    retry["max_attempts"] = 1
                if retry.get("backoff_seconds", 1) < 1:
                    retry["backoff_seconds"] = 1
                retry.setdefault("exponential_backoff", True)
                action["retry"] = retry

            # Ensure required fields are present
            spec_data.setdefault('id', str(uuid.uuid4()))
            spec_data.setdefault('created_at', datetime.utcnow().isoformat())
            spec_data.setdefault('updated_at', datetime.utcnow().isoformat())
            spec_data.setdefault('draft', True)
            
            # Create AutomationSpec object
            spec = AutomationSpec.from_dict(spec_data)
            return spec
            
        except Exception as e:
            logger.error(f"Error generating spec: {e}")
            # Return a basic spec structure
            return self._create_fallback_spec(original_prompt, plan)
    
    def _create_fallback_spec(self, prompt: str, plan: Dict[str, Any]) -> AutomationSpec:
        """Create a fallback automation spec when generation fails"""
        
        # Extract basic info from plan
        purpose = plan.get('purpose', f"Automation: {prompt}")
        trigger_analysis = plan.get('trigger_analysis', {})
        action_sequence = plan.get('action_sequence', [])
        
        # Determine trigger type
        trigger_type = TriggerType.MANUAL
        trigger_config = TriggerConfig()
        
        if trigger_analysis.get('type') == 'schedule':
            trigger_type = TriggerType.SCHEDULE
            trigger_config.cron = trigger_analysis.get('cron', '0 9 * * *')  # Daily at 9 AM
        elif trigger_analysis.get('type') == 'event':
            trigger_type = TriggerType.EVENT
            trigger_config.webhook_url = trigger_analysis.get('webhook_url', 'https://example.com/webhook')
        
        # Create actions from sequence
        actions = []
        for i, action_info in enumerate(action_sequence):
            tool = action_info.get('tool', 'api_call')
            action = AutomationAction(
                tool=tool,
                inputs=action_info.get('inputs', {}),
                timeout_seconds=action_info.get('timeout', 300),
                retry=RetryConfig(
                    max_attempts=action_info.get('max_retries', 3),
                    backoff_seconds=action_info.get('backoff', 60)
                )
            )
            actions.append(action)
        
        # Default notification config
        notification_config = NotificationConfig(
            channels=[NotificationChannel.EMAIL],
            events=[NotificationEvent.SUCCESS, NotificationEvent.FAILURE]
        )
        
        # Create the spec
        spec = AutomationSpec(
            id=str(uuid.uuid4()),
            name=f"Auto-generated: {prompt[:50]}...",
            description=purpose,
            trigger_type=trigger_type,
            trigger_config=trigger_config,
            actions=actions,
            notifications=notification_config,
            run_policy=RunPolicy(),
            draft=True,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        
        return spec
    
    async def _validate_spec(self, spec: AutomationSpec) -> Dict[str, Any]:
        """Validate the automation specification"""
        
        validation_result = {
            "valid": True,
            "errors": [],
            "warnings": [],
            "suggestions": []
        }
        
        try:
            # Basic validation (Pydantic will catch schema issues)
            spec.validate_execution_context({})
            
            # Additional business logic validation
            if len(spec.actions) == 0:
                validation_result["errors"].append("Automation must have at least one action")
                validation_result["valid"] = False
            
            # Check for reasonable timeouts
            for action in spec.actions:
                if action.timeout_seconds > 1800:  # 30 minutes
                    validation_result["warnings"].append(
                        f"Action '{action.tool}' has a very long timeout ({action.timeout_seconds}s)"
                    )
            
            # Check notification configuration
            if not spec.notifications.channels:
                validation_result["warnings"].append("No notification channels configured")
            
            # Check trigger configuration
            if spec.trigger_type == TriggerType.SCHEDULE and not spec.trigger_config.cron:
                validation_result["errors"].append("Schedule trigger requires cron expression")
                validation_result["valid"] = False
            
            if spec.trigger_type == TriggerType.EVENT and not spec.trigger_config.webhook_url:
                validation_result["warnings"].append("Event trigger without webhook URL may not work")
            
        except Exception as e:
            validation_result["valid"] = False
            validation_result["errors"].append(f"Validation error: {str(e)}")
        
        return validation_result
    
    async def refine_automation(
        self, 
        spec: AutomationSpec, 
        feedback: str,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Refine an existing automation based on feedback"""
        
        refinement_prompt = f"""
You are an automation refinement expert. Refine the following automation specification based on user feedback.

Current Automation Spec:
{spec.json(indent=2)}

User Feedback: {feedback}

Context: {json.dumps(context or {}, indent=2)}

Please refine the automation specification to address the feedback while maintaining the core functionality.
Respond with ONLY a valid JSON object that matches the AutomationSpec schema.
"""
        
        try:
            response = self.model.generate_content(refinement_prompt)
            spec_text = response.text
            
            # Extract JSON from response
            if "```json" in spec_text:
                json_start = spec_text.find("```json") + 7
                json_end = spec_text.find("```", json_start)
                spec_json = spec_text[json_start:json_end].strip()
            else:
                start_idx = spec_text.find('{')
                end_idx = spec_text.rfind('}') + 1
                spec_json = spec_text[start_idx:end_idx]
            
            spec_data = json.loads(spec_json)
            
            # Preserve original metadata
            spec_data['id'] = spec.id
            spec_data['created_at'] = spec.created_at.isoformat() if spec.created_at else datetime.utcnow().isoformat()
            spec_data['updated_at'] = datetime.utcnow().isoformat()
            spec_data['created_by'] = spec.created_by
            
            # Create refined spec
            refined_spec = AutomationSpec.from_dict(spec_data)
            validation_result = await self._validate_spec(refined_spec)
            
            return {
                "status": "success",
                "automation_spec": refined_spec,
                "validation": validation_result,
                "refinement_applied": True
            }
            
        except Exception as e:
            logger.error(f"Error refining automation: {e}")
            return {
                "status": "error",
                "error": str(e),
                "automation_spec": spec
            }
    
    def get_automation_preview(self, spec: AutomationSpec) -> Dict[str, Any]:
        """Generate a preview of what the automation will do"""
        
        return {
            "name": spec.name,
            "description": spec.description,
            "trigger_summary": self._get_trigger_summary(spec),
            "action_summary": self._get_action_summary(spec),
            "notification_summary": self._get_notification_summary(spec),
            "execution_policy": {
                "max_concurrency": spec.run_policy.max_concurrency,
                "rate_limit": spec.run_policy.rate_limit_per_minute,
                "timeout": spec.run_policy.timeout_seconds
            },
            "estimated_complexity": len(spec.actions),
            "preview_text": spec.get_preview_description()
        }
    
    def _get_trigger_summary(self, spec: AutomationSpec) -> str:
        """Get human-readable trigger summary"""
        if spec.trigger_type == TriggerType.MANUAL:
            return "Manual trigger - runs when user starts it"
        elif spec.trigger_type == TriggerType.SCHEDULE:
            return f"Scheduled trigger - runs on cron: {spec.trigger_config.cron}"
        elif spec.trigger_type == TriggerType.EVENT:
            return f"Event trigger - runs on webhook: {spec.trigger_config.webhook_url}"
        return "Unknown trigger type"
    
    def _get_action_summary(self, spec: AutomationSpec) -> List[str]:
        """Get human-readable action summary"""
        summaries = []
        for i, action in enumerate(spec.actions, 1):
            summary = f"{i}. {action.tool}"
            if action.inputs:
                summary += f" with {len(action.inputs)} parameters"
            if action.timeout_seconds != 300:
                summary += f" (timeout: {action.timeout_seconds}s)"
            summaries.append(summary)
        return summaries
    
    def _get_notification_summary(self, spec: AutomationSpec) -> str:
        """Get human-readable notification summary"""
        channels = ", ".join(spec.notifications.channels)
        events = ", ".join(spec.notifications.events)
        return f"Notifications via {channels} on {events}"
