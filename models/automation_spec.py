from pydantic import BaseModel, Field, validator
from typing import List, Dict, Any, Optional, Union, Literal
from datetime import datetime
from enum import Enum
import json


class TriggerType(str, Enum):
    """Types of automation triggers"""
    MANUAL = "manual"
    SCHEDULE = "schedule"
    EVENT = "event"


class NotificationChannel(str, Enum):
    """Notification channels"""
    EMAIL = "email"
    SLACK = "slack"
    WEBHOOK = "webhook"


class NotificationEvent(str, Enum):
    """Notification events"""
    SUCCESS = "success"
    FAILURE = "failure"
    START = "start"
    COMPLETE = "complete"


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
    filters: Dict[str, Any] = Field(default={}, description="Event filters")
    timezone: str = Field(default="UTC", description="Timezone for schedule triggers")


class NotificationConfig(BaseModel):
    """Notification configuration"""
    channels: List[NotificationChannel] = Field(description="Notification channels")
    events: List[NotificationEvent] = Field(description="Events to notify on")
    recipients: Dict[str, List[str]] = Field(default={}, description="Recipients per channel")
    template: Optional[str] = Field(default=None, description="Custom notification template")


class RunPolicy(BaseModel):
    """Execution policy for automations"""
    max_concurrency: int = Field(default=1, ge=1, le=10, description="Maximum concurrent executions")
    rate_limit_per_minute: int = Field(default=10, ge=1, le=1000, description="Rate limit per minute")
    timeout_seconds: int = Field(default=1800, ge=60, le=7200, description="Overall automation timeout")


class AutomationSpec(BaseModel):
    """Complete automation specification schema"""
    
    # Basic information
    id: Optional[str] = Field(default=None, description="Unique automation ID")
    name: str = Field(description="Human-readable automation name")
    description: str = Field(description="Detailed description of what the automation does")
    version: str = Field(default="1.0.0", description="Automation version")
    
    # Trigger configuration
    trigger_type: TriggerType = Field(description="Type of trigger")
    trigger_config: TriggerConfig = Field(description="Detailed trigger configuration")
    
    # Actions to execute
    actions: List[AutomationAction] = Field(description="List of actions to execute")
    
    # Data and variables
    data: Dict[str, Any] = Field(default={}, description="Automation variables and data")
    
    # Permissions and security
    permissions: List[str] = Field(default=[], description="Required permission scopes")
    
    # Notifications
    notifications: NotificationConfig = Field(description="Notification configuration")
    
    # Execution policy
    run_policy: RunPolicy = Field(default_factory=RunPolicy, description="Execution policy")
    
    # Metadata
    created_at: Optional[datetime] = Field(default=None, description="Creation timestamp")
    updated_at: Optional[datetime] = Field(default=None, description="Last update timestamp")
    created_by: Optional[str] = Field(default=None, description="User who created the automation")
    tags: List[str] = Field(default=[], description="Automation tags")
    
    # Status and control
    enabled: bool = Field(default=True, description="Whether automation is enabled")
    draft: bool = Field(default=False, description="Whether this is a draft")
    
    @validator('trigger_type')
    def validate_trigger_type(cls, v, values):
        """Validate trigger configuration based on trigger type"""
        trigger_config = values.get('trigger_config')
        
        # Only validate if trigger_config is provided and not empty
        if trigger_config and hasattr(trigger_config, 'cron'):
            if v == TriggerType.SCHEDULE:
                if not trigger_config.cron:
                    raise ValueError("Schedule triggers must include 'cron' configuration")
            elif v == TriggerType.EVENT:
                if not trigger_config.webhook_url and not trigger_config.filters:
                    raise ValueError("Event triggers must include 'webhook_url' or 'filters'")
        
        return v
    
    @validator('actions')
    def validate_actions(cls, v):
        """Validate actions configuration"""
        if not v:
            raise ValueError("Automation must have at least one action")
        
        # Check for duplicate tool names in sequence (allow duplicates for now)
        # tool_names = [action.tool for action in v]
        # if len(tool_names) != len(set(tool_names)):
        #     raise ValueError("Duplicate tool names in action sequence")
        
        return v
    
    @validator('notifications')
    def validate_notifications(cls, v):
        """Validate notification configuration"""
        if not v.channels:
            raise ValueError("At least one notification channel must be specified")
        
        if not v.events:
            raise ValueError("At least one notification event must be specified")
        
        return v
    
    def to_json_schema(self) -> Dict[str, Any]:
        """Export as JSON Schema for frontend validation"""
        return self.schema()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return self.dict()
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AutomationSpec':
        """Create from dictionary"""
        return cls(**data)
    
    def validate_execution_context(self, context: Dict[str, Any]) -> bool:
        """Validate that execution context has required data"""
        # Check if all required variables are available
        required_vars = set()
        for action in self.actions:
            for mapping in action.mappings:
                if mapping.source.startswith('var.'):
                    required_vars.add(mapping.source[4:])  # Remove 'var.' prefix
        
        available_vars = set(context.get('variables', {}).keys())
        missing_vars = required_vars - available_vars
        
        if missing_vars:
            raise ValueError(f"Missing required variables: {missing_vars}")
        
        return True
    
    def get_preview_description(self) -> str:
        """Generate a human-readable preview of what the automation will do"""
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


class AutomationDraft(BaseModel):
    """Draft automation for editing and validation"""
    id: str = Field(description="Draft ID")
    spec: AutomationSpec = Field(description="Automation specification")
    status: Literal["draft", "validating", "valid", "invalid"] = Field(default="draft")
    validation_errors: List[str] = Field(default=[], description="Validation errors")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class AutomationExecution(BaseModel):
    """Execution instance of an automation"""
    id: str = Field(description="Execution ID")
    automation_id: str = Field(description="Automation ID")
    status: Literal["pending", "running", "completed", "failed", "cancelled"] = Field(default="pending")
    started_at: Optional[datetime] = Field(default=None)
    completed_at: Optional[datetime] = Field(default=None)
    error_message: Optional[str] = Field(default=None)
    execution_context: Dict[str, Any] = Field(default={})
    results: List[Dict[str, Any]] = Field(default=[], description="Action execution results")
    logs: List[str] = Field(default=[], description="Execution logs")


class AutomationJob(BaseModel):
    """Job queue item for automation execution"""
    id: str = Field(description="Job ID")
    automation_id: str = Field(description="Automation ID")
    execution_id: str = Field(description="Execution ID")
    priority: int = Field(default=0, description="Job priority")
    scheduled_at: Optional[datetime] = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    retry_count: int = Field(default=0)
    max_retries: int = Field(default=3)
