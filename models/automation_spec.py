from pydantic import BaseModel, Field, validator
from typing import List, Dict, Any, Optional, Union, Literal
from datetime import datetime
from enum import Enum
import json


# ─────────────────────────────────────────────
# ENUMS & BASIC CONFIGURATION
# ─────────────────────────────────────────────

class TriggerType(str, Enum):
    """Types of automation triggers"""
    MANUAL = "manual"
    SCHEDULE = "schedule"
    EVENT = "event"


class NotificationChannel(str):
    """
    Notification channels (extensible, safe for DB and AI-generated specs)

    Allows new integrations like WhatsApp, Telegram, Discord without breaking validation.
    Unknown channels default to 'webhook' or 'email' as fallback.
    """

    allowed = {"email", "slack", "webhook"}

    @classmethod
    def normalize(cls, value: str) -> str:
        """Normalize channel value safely."""
        if not isinstance(value, str):
            return "email"
        v = value.lower().strip()
        mapping = {
            "whatsapp": "webhook",
            "telegram": "webhook",
            "discord": "webhook",
            "sms": "webhook",
        }
        return mapping.get(v, v if v in cls.allowed else "webhook")


class NotificationEvent(str, Enum):
    """Notification events"""
    SUCCESS = "success"
    FAILURE = "failure"
    START = "start"
    COMPLETE = "complete"


# ─────────────────────────────────────────────
# CORE MODELS
# ─────────────────────────────────────────────

class RetryConfig(BaseModel):
    """Retry configuration for actions"""
    max_attempts: int = Field(default=3, ge=1, le=10, description="Maximum retry attempts")
    backoff_seconds: int = Field(default=60, ge=1, le=3600, description="Backoff delay in seconds")
    exponential_backoff: bool = Field(default=True, description="Use exponential backoff")


class ActionMapping(BaseModel):
    """Mapping configuration for action inputs"""
    source: str = Field(description="Source field or variable")
    target: str = Field(description="Target field in action inputs")
    transform: Optional[str] = Field(default=None, description="Optional transformation function")


class AutomationAction(BaseModel):
    """Individual action in an automation"""
    tool: str = Field(description="Tool or service to execute")
    inputs: Dict[str, Any] = Field(description="Input parameters for the tool")
    mappings: List[ActionMapping] = Field(default=[], description="Input mappings from variables")
    timeout_seconds: int = Field(default=300, ge=1, le=3600, description="Action timeout in seconds")
    retry: RetryConfig = Field(default_factory=RetryConfig, description="Retry configuration")
    condition: Optional[str] = Field(default=None, description="Optional condition to execute action")


class TriggerConfig(BaseModel):
    """Configuration for automation triggers"""
    cron: Optional[str] = Field(default=None, description="Cron expression for schedule triggers")
    webhook_url: Optional[str] = Field(default=None, description="Webhook URL for event triggers")
    filters: Dict[str, Any] = Field(default_factory=dict, description="Event filters")
    timezone: str = Field(default="UTC", description="Timezone for schedule triggers")


class NotificationConfig(BaseModel):
    """Notification configuration (extensible)"""
    channels: List[str] = Field(description="Notification channels (extensible)")
    events: List[str] = Field(description="Events to notify on")
    recipients: Dict[str, List[str]] = Field(default_factory=dict)
    template: Optional[str] = Field(default=None)

    @validator("channels", pre=True, always=True)
    def normalize_channels(cls, v):
        """Normalize and validate notification channels."""
        if isinstance(v, str):
            v = [v]
        return [NotificationChannel.normalize(ch) for ch in v or ["email"]]

    @validator("events", pre=True, always=True)
    def normalize_events(cls, v):
        """Normalize and validate event names."""
        if isinstance(v, str):
            v = [v]
        valid = {"success", "failure", "start", "complete"}
        mapped = [str(e).lower().replace("on_", "") for e in v or []]
        return [m if m in valid else "success" for m in mapped]


class RunPolicy(BaseModel):
    """Execution policy for automations"""
    max_concurrency: int = Field(default=1, ge=1, le=10)
    rate_limit_per_minute: int = Field(default=10, ge=1, le=1000)
    timeout_seconds: int = Field(default=1800, ge=60, le=7200)


# ─────────────────────────────────────────────
# MAIN AUTOMATION SPECIFICATION
# ─────────────────────────────────────────────

class AutomationSpec(BaseModel):
    """Complete automation specification schema"""

    # Basic information
    id: Optional[str] = Field(default=None, description="Unique automation ID")
    name: str = Field(description="Human-readable automation name")
    description: str = Field(description="Detailed description of what the automation does")
    version: str = Field(default="1.0.0", description="Automation version")
    workspace_id: Optional[str] = Field(default=None, description="Associated workspace ID")

    # Trigger configuration
    trigger_type: TriggerType = Field(description="Type of trigger")
    trigger_config: TriggerConfig = Field(description="Detailed trigger configuration")

    # Actions to execute
    actions: List[AutomationAction] = Field(description="List of actions to execute")

    # Data and variables
    data: Dict[str, Any] = Field(default_factory=dict, description="Automation variables and data")

    # Permissions and security
    permissions: List[str] = Field(default_factory=list, description="Required permission scopes")

    # Notifications
    notifications: NotificationConfig = Field(description="Notification configuration")

    # Execution policy
    run_policy: RunPolicy = Field(default_factory=RunPolicy, description="Execution policy")

    # Metadata
    created_at: Optional[datetime] = Field(default=None)
    updated_at: Optional[datetime] = Field(default=None)
    created_by: Optional[str] = Field(default=None)
    tags: List[str] = Field(default_factory=list)

    # Status and control
    enabled: bool = Field(default=True)
    draft: bool = Field(default=False)

    # ─────────────────────────────────────────────
    # VALIDATION
    # ─────────────────────────────────────────────

    @validator("trigger_type")
    def validate_trigger_type(cls, v, values):
        """Ensure correct config is provided for trigger type."""
        trigger_config = values.get("trigger_config")
        if trigger_config:
            if v == TriggerType.SCHEDULE and not trigger_config.cron:
                raise ValueError("Schedule triggers must include 'cron' configuration")
            if v == TriggerType.EVENT and not (trigger_config.webhook_url or trigger_config.filters):
                raise ValueError("Event triggers must include 'webhook_url' or 'filters'")
        return v

    @validator("actions")
    def validate_actions(cls, v):
        """Ensure at least one valid action exists."""
        if not v:
            raise ValueError("Automation must have at least one action.")
        return v

    @validator("created_at", pre=True, always=True)
    def set_created_at(cls, v):
        """Default creation timestamp."""
        return v or datetime.utcnow()

    @validator("updated_at", pre=True, always=True)
    def set_updated_at(cls, v):
        """Default update timestamp."""
        return v or datetime.utcnow()

    # ─────────────────────────────────────────────
    # UTILITIES
    # ─────────────────────────────────────────────

    def to_json_schema(self) -> Dict[str, Any]:
        """Export as JSON Schema for frontend validation."""
        return self.schema()

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return self.dict()

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AutomationSpec":
        """Create from dictionary."""
        return cls(**data)

    def validate_execution_context(self, context: Dict[str, Any]) -> bool:
        """Validate that execution context includes all required variables."""
        required_vars = set()
        for action in self.actions:
            for mapping in action.mappings:
                if mapping.source.startswith("var."):
                    required_vars.add(mapping.source[4:])
        available_vars = set(context.get("variables", {}).keys())
        missing_vars = required_vars - available_vars
        if missing_vars:
            raise ValueError(f"Missing required variables: {missing_vars}")
        return True

    def ensure_db_safe(self):
        """Extra check before inserting into Prisma DB."""
        if len(self.name) > 255:
            raise ValueError("Workflow name too long.")
        if len(json.dumps(self.data)) > 100000:
            raise ValueError("Data payload too large for DB insert.")
        if not self.actions:
            raise ValueError("At least one action required before DB insert.")

    def to_prisma_dict(self) -> Dict[str, Any]:
        """Convert to Prisma-compatible dict for workflow creation."""
        return {
            "name": self.name,
            "description": self.description,
            "status": "draft" if self.draft else "active",
            "workspaceId": self.workspace_id,
            "userId": self.created_by,
            "createdAt": self.created_at,
            "updatedAt": self.updated_at,
            "steps": {
                "create": [
                    {
                        "type": action.tool,
                        "config": action.inputs,
                        "order": idx,
                        "status": "active",
                    }
                    for idx, action in enumerate(self.actions)
                ]
            },
        }

    def get_preview_description(self) -> str:
        """Readable summary for frontend previews or logs."""
        action_descriptions = []
        for i, action in enumerate(self.actions, 1):
            desc = f"{i}. Execute {action.tool}"
            if action.inputs:
                desc += f" with parameters: {list(action.inputs.keys())}"
            action_descriptions.append(desc)

        trigger_desc = f"Triggered by {self.trigger_type.value}"
        if self.trigger_type == TriggerType.SCHEDULE:
            trigger_desc += f" (cron: {self.trigger_config.cron})"
        elif self.trigger_type == TriggerType.EVENT:
            trigger_desc += f" (webhook: {self.trigger_config.webhook_url})"

        return f"""
Automation: {self.name}
Description: {self.description}
{trigger_desc}

Actions:
{chr(10).join(action_descriptions)}

Notifications: {', '.join(self.notifications.channels)} on {', '.join(self.notifications.events)}
        """.strip()


# ─────────────────────────────────────────────
# SUPPORTING MODELS
# ─────────────────────────────────────────────

class AutomationDraft(BaseModel):
    """Draft automation for editing and validation"""
    id: str = Field(description="Draft ID")
    spec: AutomationSpec = Field(description="Automation specification")
    status: Literal["draft", "validating", "valid", "invalid"] = Field(default="draft")
    validation_errors: List[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class AutomationExecution(BaseModel):
    """Execution instance of an automation"""
    id: str = Field(description="Execution ID")
    automation_id: str = Field(description="Automation ID")
    status: Literal["pending", "running", "completed", "failed", "cancelled"] = Field(default="pending")
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    execution_context: Dict[str, Any] = Field(default_factory=dict)
    results: List[Dict[str, Any]] = Field(default_factory=list)
    logs: List[str] = Field(default_factory=list)


class AutomationJob(BaseModel):
    """Job queue item for automation execution"""
    id: str = Field(description="Job ID")
    automation_id: str = Field(description="Automation ID")
    execution_id: str = Field(description="Execution ID")
    priority: int = Field(default=0)
    scheduled_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    retry_count: int = Field(default=0)
    max_retries: int = Field(default=3)
