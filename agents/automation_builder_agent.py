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
    RetryConfig,
    RunPolicy
)

logger = logging.getLogger(__name__)


class AutomationBuilderAgent:
    """Agent for building and refining automation specifications from natural language prompts"""

    def __init__(self):
        self.api_key = config.GOOGLE_API_KEY
        if not self.api_key:
            raise ValueError("GOOGLE_API_KEY not configured")

        genai.configure(api_key=self.api_key)
        self.model = genai.GenerativeModel('gemini-2.0-flash-exp')

        # Available tools and their purposes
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
            "wait": "Wait for specified time or conditions",
        }

    # ---------------------------
    # Public API
    # ---------------------------

    async def build_automation_from_prompt(
        self,
        prompt: str,
        context: Optional[Dict[str, Any]] = None,
        stream: bool = False
    ):
        """Build an automation spec from a natural language description."""
        try:
            if stream:
                return self._build_with_streaming(prompt, context)
            return await self._build_direct(prompt, context)
        except Exception as e:
            logger.error(f"Error building automation: {e}")
            return {"status": "error", "error": str(e), "automation_spec": None}

    async def refine_automation(
        self,
        spec: AutomationSpec,
        feedback: str,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Refine an existing automation spec based on user feedback."""
        refinement_prompt = f"""
You are an automation refinement expert. Refine the following automation specification based on user feedback.

Current Automation Spec:
{spec.json(indent=2)}

User Feedback: {feedback}

Context: {json.dumps(context or {}, indent=2)}

Please output ONLY a valid JSON object that matches the AutomationSpec schema.
"""
        try:
            response = self.model.generate_content(refinement_prompt)
            spec_text = response.text
            refined_data = self._extract_json_from_text(spec_text)

            # Preserve metadata
            refined_data['id'] = spec.id
            refined_data['created_at'] = spec.created_at.isoformat() if spec.created_at else datetime.utcnow().isoformat()
            refined_data['updated_at'] = datetime.utcnow().isoformat()
            refined_data['created_by'] = spec.created_by

            refined_spec = AutomationSpec.from_dict(refined_data)
            validation = await self._validate_spec(refined_spec)

            return {
                "status": "success",
                "automation_spec": refined_spec,
                "validation": validation,
                "refinement_applied": True,
            }

        except Exception as e:
            logger.error(f"Error refining automation: {e}")
            return {"status": "error", "error": str(e), "automation_spec": spec}

    def get_automation_preview(self, spec: AutomationSpec) -> Dict[str, Any]:
        """Generate a lightweight preview summary of the automation."""
        return {
            "name": spec.name,
            "description": spec.description,
            "trigger_summary": self._get_trigger_summary(spec),
            "action_summary": self._get_action_summary(spec),
            "notification_summary": self._get_notification_summary(spec),
            "execution_policy": {
                "max_concurrency": spec.run_policy.max_concurrency,
                "rate_limit": spec.run_policy.rate_limit_per_minute,
                "timeout": spec.run_policy.timeout_seconds,
            },
            "estimated_complexity": len(spec.actions),
            "preview_text": spec.get_preview_description(),
        }

    # ---------------------------
    # Core builder logic
    # ---------------------------

    async def _build_direct(self, prompt: str, context: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Build automation spec in one go."""
        plan = await self._create_plan(prompt, context)
        spec = await self._generate_spec_from_plan(plan, prompt, context)
        validation = await self._validate_spec(spec)
        return {
            "status": "success",
            "automation_spec": spec,
            "plan": plan,
            "validation": validation,
            "draft_id": str(uuid.uuid4()),
        }

    async def _build_with_streaming(
        self,
        prompt: str,
        context: Optional[Dict[str, Any]]
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Stream progress updates while building automation spec."""
        yield {"type": "status", "message": "Planning automation...", "phase": "planning"}
        plan = await self._create_plan(prompt, context)
        yield {"type": "plan", "plan": plan, "phase": "planning_complete"}

        yield {"type": "status", "message": "Generating specification...", "phase": "generating"}
        spec = await self._generate_spec_from_plan(plan, prompt, context)
        yield {"type": "spec_draft", "spec": spec, "phase": "generation_complete"}

        yield {"type": "status", "message": "Validating specification...", "phase": "validating"}
        validation = await self._validate_spec(spec)
        yield {"type": "validation", "validation": validation, "phase": "validation_complete"}

        yield {
            "type": "complete",
            "automation_spec": spec,
            "plan": plan,
            "validation": validation,
            "draft_id": str(uuid.uuid4()),
            "phase": "complete",
        }

    async def _create_plan(self, prompt: str, context: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Ask Gemini to plan automation structure."""
        planning_prompt = f"""
Analyze the user request and propose a structured automation plan.

Request: {prompt}
Context: {json.dumps(context or {}, indent=2)}
Available Tools: {json.dumps(self.available_tools, indent=2)}

Return ONLY a valid JSON object with:
- purpose
- trigger_analysis
- action_sequence
- data_requirements
- notification_needs
- error_handling
- complexity_score
"""
        try:
            response = self.model.generate_content(planning_prompt)
            return self._extract_json_from_text(response.text)
        except Exception as e:
            logger.error(f"Plan creation failed: {e}")
            return {
                "purpose": f"Automation based on: {prompt}",
                "trigger_analysis": {"type": "manual"},
                "action_sequence": [{"tool": "api_call", "description": "Default action"}],
                "data_requirements": [],
                "notification_needs": {"channels": ["email"], "events": ["success", "failure"]},
                "error_handling": {"retry": True, "notify_on_failure": True},
                "complexity_score": 3,
            }

    async def _generate_spec_from_plan(
        self, plan: Dict[str, Any], prompt: str, context: Optional[Dict[str, Any]]
    ) -> AutomationSpec:
        """Ask Gemini to generate a valid AutomationSpec JSON."""
        spec_prompt = f"""
Convert the plan into a complete AutomationSpec JSON.

Request: {prompt}
Plan: {json.dumps(plan, indent=2)}
Context: {json.dumps(context or {}, indent=2)}

Use the AutomationSpec schema strictly. Return ONLY valid JSON.
"""
        try:
            response = self.model.generate_content(spec_prompt)
            spec_data = self._extract_json_from_text(response.text)

            # Normalize missing fields for validation
            spec_data.setdefault("id", str(uuid.uuid4()))
            spec_data.setdefault("created_at", datetime.utcnow().isoformat())
            spec_data.setdefault("updated_at", datetime.utcnow().isoformat())
            spec_data.setdefault("draft", True)

            # Ensure each action has retry config
            for action in spec_data.get("actions", []):
                action.setdefault("retry", {"max_attempts": 3, "backoff_seconds": 60, "exponential_backoff": True})

            return AutomationSpec.from_dict(spec_data)

        except Exception as e:
            logger.error(f"Spec generation failed: {e}")
            return self._create_fallback_spec(prompt, plan)

    # ---------------------------
    # Helpers & Validation
    # ---------------------------

    def _extract_json_from_text(self, text: str) -> Dict[str, Any]:
        """Extract JSON from Gemini model text responses."""
        try:
            if "```json" in text:
                start = text.find("```json") + 7
                end = text.find("```", start)
                return json.loads(text[start:end].strip())
            start = text.find("{")
            end = text.rfind("}") + 1
            return json.loads(text[start:end])
        except Exception as e:
            logger.error(f"JSON extraction failed: {e}")
            return {}

    async def _validate_spec(self, spec: AutomationSpec) -> Dict[str, Any]:
        """Validate generated spec for schema and logical correctness."""
        result = {"valid": True, "errors": [], "warnings": []}
        try:
            spec.validate_execution_context({})
            if not spec.actions:
                result["valid"] = False
                result["errors"].append("At least one action is required.")
            if spec.trigger_type == TriggerType.SCHEDULE and not spec.trigger_config.cron:
                result["valid"] = False
                result["errors"].append("Scheduled trigger requires a cron expression.")
        except Exception as e:
            result["valid"] = False
            result["errors"].append(str(e))
        return result

    def _create_fallback_spec(self, prompt: str, plan: Dict[str, Any]) -> AutomationSpec:
        """Fallback spec if Gemini generation fails."""
        trigger_type = TriggerType.MANUAL
        trigger_config = TriggerConfig()
        actions = [
            AutomationAction(tool="api_call", inputs={}, timeout_seconds=300, retry=RetryConfig())
        ]
        notifications = NotificationConfig(
            channels=[NotificationChannel.EMAIL], events=[NotificationEvent.SUCCESS, NotificationEvent.FAILURE]
        )
        return AutomationSpec(
            id=str(uuid.uuid4()),
            name=f"Auto-generated: {prompt[:50]}...",
            description=plan.get("purpose", prompt),
            trigger_type=trigger_type,
            trigger_config=trigger_config,
            actions=actions,
            notifications=notifications,
            run_policy=RunPolicy(),
            draft=True,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )

    # ---------------------------
    # Preview Helpers
    # ---------------------------

    def _get_trigger_summary(self, spec: AutomationSpec) -> str:
        if spec.trigger_type == TriggerType.MANUAL:
            return "Manual trigger – runs on user action."
        if spec.trigger_type == TriggerType.SCHEDULE:
            return f"Scheduled trigger – cron: {spec.trigger_config.cron}"
        if spec.trigger_type == TriggerType.EVENT:
            return f"Event trigger – webhook: {spec.trigger_config.webhook_url}"
        return "Unknown trigger type"

    def _get_action_summary(self, spec: AutomationSpec) -> List[str]:
        summaries = []
        for i, action in enumerate(spec.actions, 1):
            details = f"{i}. {action.tool}"
            if action.inputs:
                details += f" with {len(action.inputs)} params"
            summaries.append(details)
        return summaries

    def _get_notification_summary(self, spec: AutomationSpec) -> str:
        ch = ", ".join(spec.notifications.channels)
        ev = ", ".join(spec.notifications.events)
        return f"Notifications via {ch} on {ev}"
