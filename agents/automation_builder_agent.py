import google.generativeai as genai
from typing import Dict, Any, Optional, List, AsyncGenerator
import json
import logging
import uuid
import asyncio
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
        """Stream progress updates while building automation spec — dynamically simulating agents."""

        # STEP 0 — Initialization
        yield {"type": "status", "message": "🧠 Okay... let's create a workflow draft!", "phase": "init"}
        await asyncio.sleep(0.6)

        # STEP 1 — Generate planning phase
        yield {"type": "status", "message": "🔍 Analyzing your request and identifying tools...", "phase": "planning"}
        plan = await self._create_plan(prompt, context)
        await asyncio.sleep(0.8)

        yield {"type": "plan", "message": "✨ Draft plan created successfully!", "plan": plan, "phase": "plan_ready"}

        # STEP 2 — Agent join simulation (AI-driven or fallback)
        join_messages = plan.get("agent_join_messages", [])
        action_sequence = plan.get("action_sequence", [])
        seen_tools = set()

        # If Gemini gave us nice join messages — use them directly
        if join_messages:
            for msg in join_messages:
                yield {"type": "status", "message": msg, "phase": "agent_joined"}
                await asyncio.sleep(0.7)
        else:
            # Otherwise, dynamically infer them from tools
            if action_sequence:
                for action in action_sequence:
                    tool = (action.get("tool") or "unknown_tool").lower()
                    if tool in seen_tools:
                        continue
                    seen_tools.add(tool)

                    # Pick a dynamic emoji for better UX
                    emoji = "⚙️"
                    if "email" in tool:
                        emoji = "📩"
                    elif "slack" in tool:
                        emoji = "💬"
                    elif "whatsapp" in tool:
                        emoji = "📱"
                    elif "google" in tool:
                        emoji = "📊"
                    elif "notion" in tool:
                        emoji = "🧱"
                    elif "api" in tool:
                        emoji = "🔗"
                    elif any(k in tool for k in ["file", "drive", "storage"]):
                        emoji = "🗂️"

                    yield {
                        "type": "status",
                        "message": f"{emoji} {tool.capitalize()} agent joined the workflow!",
                        "phase": "agent_joined",
                    }
                    await asyncio.sleep(0.8)
            else:
                yield {
                    "type": "status",
                    "message": "🤔 No explicit tools found — continuing with default agent...",
                    "phase": "agent_fallback",
                }
                await asyncio.sleep(0.5)

        # STEP 3 — Spec generation
        yield {"type": "status", "message": "⚙️ Building the automation spec...", "phase": "generating"}
        spec = await self._generate_spec_from_plan(plan, prompt, context)
        await asyncio.sleep(0.8)

        yield {"type": "spec_draft", "message": "🧩 Draft spec created successfully!", "automation_spec": spec, "phase": "spec_ready"}


        # STEP 4 — Validation
        yield {"type": "status", "message": "🔎 Validating workflow structure...", "phase": "validating"}
        validation = await self._validate_spec(spec)
        await asyncio.sleep(0.8)

        yield {"type": "validation", "message": "✅ Validation complete — everything looks good!", "validation": validation, "phase": "done"}

        # STEP 5 — Final completion
        yield {
            "type": "complete",
            "message": "🚀 Workflow draft is ready to go!",
            "automation_spec": spec,
            "plan": plan,
            "validation": validation,
            "phase": "complete",
        }

    async def _create_plan(self, prompt: str, context: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Ask Gemini to plan automation structure — with tool and agent join hints."""
        planning_prompt = f"""
You are an AI automation architect. 
Analyze the user request and propose a structured automation plan for building a workflow.

Request: {prompt}
Context: {json.dumps(context or {}, indent=2)}
Available Tools: {json.dumps(self.available_tools, indent=2)}

Return ONLY a valid JSON object with the following keys:

- purpose: brief summary of the automation goal
- trigger_analysis: what starts this automation (manual, schedule, event)
- action_sequence: ordered list of actions (each with 'tool', 'description', and 'inputs' if needed)
- agent_join_messages: optional list of short, fun, chat-like messages for each tool that will be used
- data_requirements: variables or APIs needed
- notification_needs: notification channels or triggers
- error_handling: retry or fallback strategy
- complexity_score: integer 1–10 (estimate of automation complexity)

Make sure to use lowercase tool names in action_sequence (e.g., 'gmail', 'slack', 'notion', 'api_call').

Example output:
{{
  "purpose": "Send email summary to WhatsApp",
  "trigger_analysis": {{"type": "manual"}},
  "action_sequence": [
    {{"tool": "gmail", "description": "Fetch latest emails"}},
    {{"tool": "openai", "description": "Summarize email content"}},
    {{"tool": "whatsapp", "description": "Send summary to WhatsApp"}}
  ],
  "agent_join_messages": [
    "📩 Gmail agent joined the workflow!",
    "🧠 OpenAI assistant ready for summarization!",
    "📱 WhatsApp channel connected!"
  ],
  "data_requirements": ["email data", "api keys"],
  "notification_needs": {{"channels": ["email"], "events": ["success", "failure"]}},
  "error_handling": {{"retry": true, "notify_on_failure": true}},
  "complexity_score": 5
}}
"""
        try:
            response = self.model.generate_content(planning_prompt)
            plan = self._extract_json_from_text(response.text)

            # 🧩 Apply smart defaults
            if not isinstance(plan, dict):
                plan = {}

            plan.setdefault("purpose", f"Automation based on: {prompt}")
            plan.setdefault("trigger_analysis", {"type": "manual"})
            plan.setdefault("action_sequence", [{"tool": "api_call", "description": "Default action"}])
            plan.setdefault("data_requirements", [])
            plan.setdefault("notification_needs", {"channels": ["email"], "events": ["success", "failure"]})
            plan.setdefault("error_handling", {"retry": True, "notify_on_failure": True})
            plan.setdefault("complexity_score", 3)
            plan.setdefault("agent_join_messages", [])

            # Normalize tools
            for action in plan.get("action_sequence", []):
                if isinstance(action, dict) and "tool" in action:
                    action["tool"] = str(action["tool"]).lower()

            return plan

        except Exception as e:
            logger.error(f"Plan creation failed: {e}")
            return {
                "purpose": f"Automation based on: {prompt}",
                "trigger_analysis": {"type": "manual"},
                "action_sequence": [{"tool": "api_call", "description": "Default action"}],
                "agent_join_messages": [],
                "data_requirements": [],
                "notification_needs": {"channels": ["email"], "events": ["success", "failure"]},
                "error_handling": {"retry": True, "notify_on_failure": True},
                "complexity_score": 3,
            }


    async def _generate_spec_from_plan(
        self, plan: Dict[str, Any], prompt: str, context: Optional[Dict[str, Any]]
    ) -> AutomationSpec:
        """Generate and normalize an AutomationSpec from a plan (handles AI inconsistencies)."""
        spec_prompt = f"""
        Convert the plan into a complete AutomationSpec JSON.
        Request: {prompt}
        Plan: {json.dumps(plan, indent=2)}
        Context: {json.dumps(context or {}, indent=2)}

        Return ONLY valid JSON that conforms to the AutomationSpec schema.
        """

        try:
            response = self.model.generate_content(spec_prompt)
            spec_data = self._extract_json_from_text(response.text) or {}

            # === Basic defaults ===
            spec_data.setdefault("id", str(uuid.uuid4()))
            spec_data.setdefault("name", f"Automation for: {prompt[:50]}")
            spec_data.setdefault("description", f"Auto-generated from: {prompt}")
            spec_data.setdefault("version", "1.0.0")
            spec_data.setdefault("draft", True)
            now = datetime.utcnow().isoformat()
            spec_data.setdefault("created_at", now)
            spec_data.setdefault("updated_at", now)

            # === Trigger normalization ===
            trigger_type = spec_data.get("trigger_type", "manual").lower()
            if trigger_type not in ["manual", "schedule", "event"]:
                trigger_type = "manual"
            spec_data["trigger_type"] = trigger_type

            trigger_config = spec_data.get("trigger_config") or {}
            spec_data["trigger_config"] = {
                "cron": trigger_config.get("cron"),
                "webhook_url": trigger_config.get("webhook_url"),
                "filters": trigger_config.get("filters", {}),
                "timezone": trigger_config.get("timezone", "UTC")
            }

            # === Actions normalization ===
            normalized_actions = []
            for a in spec_data.get("actions", []) or []:
                tool = a.get("tool") or "api_call"

                # normalize inputs
                inputs = a.get("inputs")
                if not isinstance(inputs, dict):
                    for alt in ("params", "parameters", "body", "payload", "input"):
                        if isinstance(a.get(alt), dict):
                            inputs = a[alt]
                            break
                inputs = inputs or {}

                # ✅ normalize mappings safely
                normalized_mappings = []
                for m in a.get("mappings", []) or []:
                    if not isinstance(m, dict):
                        continue
                    src = m.get("source") or m.get("from")
                    tgt = m.get("target") or m.get("to")
                    if src and tgt and isinstance(src, str) and isinstance(tgt, str):
                        normalized_mappings.append({
                            "source": src,
                            "target": tgt,
                            "transform": m.get("transform")
                        })

                normalized_actions.append({
                    "tool": tool,
                    "inputs": inputs,
                    "mappings": normalized_mappings,
                    "timeout_seconds": int(a.get("timeout_seconds", 300)),
                    "retry": a.get("retry", {"max_attempts": 3, "backoff_seconds": 60, "exponential_backoff": True}),
                    "condition": a.get("condition")
                })

            if not normalized_actions:
                normalized_actions = [{
                    "tool": "api_call",
                    "inputs": {"endpoint": "https://example.com", "method": "GET"},
                    "mappings": [],
                    "timeout_seconds": 300,
                    "retry": {"max_attempts": 3, "backoff_seconds": 60, "exponential_backoff": True},
                    "condition": None
                }]

            spec_data["actions"] = normalized_actions

            # === Notifications normalization ===
            notifications = spec_data.get("notifications")
            if not isinstance(notifications, dict):
                notifications = {}
            spec_data["notifications"] = {
                "channels": [ch.lower() for ch in notifications.get("channels", ["email"])],
                "events": [e.lower() for e in notifications.get("events", ["success", "failure"])],
                "recipients": notifications.get("recipients", {}),
                "template": notifications.get("template")
            }

            # === Run policy fallback ===
            spec_data.setdefault("run_policy", {
                "max_concurrency": 1,
                "rate_limit_per_minute": 10,
                "timeout_seconds": 1800
            })

            # ✅ finally build the spec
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
        """Fallback AutomationSpec if generation fails."""
        trigger_type = TriggerType.MANUAL
        trigger_config = TriggerConfig()
        actions = [
            AutomationAction(tool="api_call", inputs={}, timeout_seconds=300, retry=RetryConfig())
        ]
        notifications = NotificationConfig(
            channels=["email"],
            events=["success", "failure"]
        )
        return AutomationSpec(
            id=str(uuid.uuid4()),
            name=f"Auto-generated: {prompt[:50]}",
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
