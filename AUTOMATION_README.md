# VaraOS AI Services - Comprehensive Automation System

## Overview

This is a comprehensive automation system that allows users to "Automate Anything from a prompt." Users can type natural language instructions, and the system builds a JSON specification of the automation, previews it in real-time, allows edits, then saves and runs it on demand or on a schedule.

## Key Features

- **Natural Language to Automation**: Convert prompts into structured automation specifications
- **Real-time Preview**: Live preview of automation behavior with SSE streaming
- **Interactive Editing**: Edit automation specs with validation and refinement
- **Multiple Trigger Types**: Manual, scheduled (cron), and event-based triggers
- **Durable Execution**: Redis-backed queue system with retry logic
- **Comprehensive Toolset**: Email, Slack, webhooks, data transformation, and more
- **Scheduling Engine**: Cron-based scheduling with timezone support
- **Event Handling**: Webhook-based event triggers with filtering

## Architecture

### Core Components

1. **AutomationSpec Schema** (`models/automation_spec.py`)
   - Pydantic models with JSON Schema export
   - Comprehensive validation and type safety
   - Support for triggers, actions, notifications, and policies

2. **Automation Builder Agent** (`agents/automation_builder_agent.py`)
   - LLM-powered automation generation
   - Structured output with planning
   - Real-time streaming and refinement

3. **FastAPI Endpoints** (`api/automation.py`)
   - Draft creation and management
   - Real-time streaming with SSE
   - Validation and finalization
   - Execution management

4. **Redis Queue System** (`automations/queue_manager.py`)
   - Durable job queuing
   - Priority-based execution
   - Retry logic with exponential backoff
   - In-memory fallback

5. **Automation Executor** (`agents/automation_executor.py`)
   - Tool execution engine
   - Retry and timeout handling
   - Variable resolution and mapping

6. **Scheduler** (`automations/scheduler.py`)
   - Cron-based scheduling
   - Webhook event handling
   - Timezone support

## API Endpoints

### Draft Management

- `POST /api/automation/draft` - Create automation draft from prompt
- `GET /api/automation/draft/{draft_id}` - Get draft details
- `PUT /api/automation/draft/{draft_id}` - Update draft with edits
- `POST /api/automation/draft/{draft_id}/refine` - Refine draft with feedback
- `GET /api/automation/draft/{draft_id}/stream` - Stream draft creation process

### Automation Management

- `POST /api/automation/finalize` - Finalize draft into production automation
- `GET /api/automation/automations` - List user's automations
- `GET /api/automation/automation/{automation_id}` - Get automation details
- `POST /api/automation/run` - Run automation immediately

### Execution Management

- `GET /api/automation/execution/{execution_id}` - Get execution status
- `GET /api/automation/execution/{execution_id}/stream` - Stream execution logs

### Scheduling and Events

- `GET /api/automation/scheduler/status` - Get scheduler status
- `POST /api/automation/webhook/{webhook_path}` - Handle webhook events

## Usage Examples

### 1. Create an Automation from Prompt

```bash
curl -X POST "http://localhost:8000/api/automation/draft" \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Send a daily email report with sales data from the database",
    "context": {
      "user_preferences": {
        "email": "user@example.com",
        "timezone": "America/New_York"
      }
    }
  }'
```

### 2. Stream Draft Creation

```bash
curl -X GET "http://localhost:8000/api/automation/draft/{draft_id}/stream" \
  -H "Accept: text/plain"
```

### 3. Refine Automation

```bash
curl -X POST "http://localhost:8000/api/automation/draft/{draft_id}/refine" \
  -H "Content-Type: application/json" \
  -d '{
    "feedback": "Make it run every Monday instead of daily, and include more detailed metrics",
    "context": {}
  }'
```

### 4. Finalize and Run

```bash
# Finalize
curl -X POST "http://localhost:8000/api/automation/finalize" \
  -H "Content-Type: application/json" \
  -d '{
    "draft_id": "draft-uuid",
    "name": "Weekly Sales Report",
    "description": "Automated weekly sales report with detailed metrics"
  }'

# Run immediately
curl -X POST "http://localhost:8000/api/automation/run" \
  -H "Content-Type: application/json" \
  -d '{
    "automation_id": "automation-uuid",
    "context": {
      "variables": {
        "report_period": "last_week"
      }
    }
  }'
```

## Automation Specification Schema

### Basic Structure

```json
{
  "id": "automation-uuid",
  "name": "Human-readable name",
  "description": "Detailed description",
  "version": "1.0.0",
  "trigger": {
    "type": "schedule",
    "config": {
      "cron": "0 9 * * 1",
      "timezone": "America/New_York"
    }
  },
  "actions": [
    {
      "tool": "database_query",
      "inputs": {
        "query": "SELECT * FROM sales WHERE date >= ?",
        "database": "sales_db"
      },
      "mappings": [
        {
          "source": "var.start_date",
          "target": "date_param"
        }
      ],
      "timeout_seconds": 300,
      "retry": {
        "max_attempts": 3,
        "backoff_seconds": 60,
        "exponential_backoff": true
      }
    },
    {
      "tool": "email",
      "inputs": {
        "to": "manager@company.com",
        "subject": "Weekly Sales Report",
        "body": "{{result.0.data}}"
      }
    }
  ],
  "data": {
    "start_date": "{{context.last_week_start}}"
  },
  "notifications": {
    "channels": ["email", "slack"],
    "events": ["success", "failure"],
    "recipients": {
      "email": ["admin@company.com"],
      "slack": ["#alerts"]
    }
  },
  "run_policy": {
    "max_concurrency": 1,
    "rate_limit_per_minute": 10,
    "timeout_seconds": 1800
  }
}
```

### Trigger Types

1. **Manual**: `{"type": "manual"}`
2. **Schedule**: `{"type": "schedule", "config": {"cron": "0 9 * * 1", "timezone": "UTC"}}`
3. **Event**: `{"type": "event", "config": {"webhook_url": "https://api.example.com/webhook", "filters": {"event_type": "order_created"}}}`

### Available Tools

- `email` - Send email notifications
- `slack` - Send Slack messages
- `webhook` - Make HTTP requests
- `data_transform` - Transform and process data
- `file_operation` - File operations
- `database_query` - Database queries
- `api_call` - Generic API calls
- `schedule_task` - Schedule other tasks
- `conditional_logic` - Conditional execution
- `loop` - Loop execution
- `wait` - Wait for conditions or time

## Configuration

### Environment Variables

```bash
# Required
GOOGLE_API_KEY=your_gemini_api_key
MICROSERVICE_API_KEY=your_service_api_key

# Redis Configuration (choose one)
# Option 1: Upstash Redis (recommended for serverless)
UPSTASH_REDIS_URL=redis://default:password@host:port

# Option 2: Upstash Redis with separate config
UPSTASH_REDIS_HOST=your-redis-host.upstash.io
UPSTASH_REDIS_PORT=6379
UPSTASH_REDIS_TOKEN=your-redis-token

# Option 3: Local Redis
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0
REDIS_PASSWORD=your_password

# Optional
DEBUG=false
LOG_LEVEL=INFO
```

### Redis Setup

For production, we recommend using Upstash Redis:

1. Sign up at [upstash.com](https://upstash.com)
2. Create a Redis database
3. Copy the connection details to your environment variables

## Development

### Running the Service

```bash
# Install dependencies
pip install -r requirements.txt

# Set up environment variables
cp env.example .env
# Edit .env with your configuration

# Run the service
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Testing

```bash
# Test the automation system
python test_service.py

# Test specific endpoints
curl http://localhost:8000/api/automation/
curl http://localhost:8000/health
```

## Production Deployment

### Docker

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Environment Considerations

1. **Redis**: Use Upstash Redis for serverless deployments
2. **Scaling**: Workers can be scaled horizontally
3. **Monitoring**: Implement proper logging and monitoring
4. **Security**: Configure CORS and authentication properly

## Advanced Features

### Custom Tools

Extend the system by adding custom tools to the executor:

```python
async def _execute_custom_tool(self, inputs: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
    # Your custom tool implementation
    return {"status": "completed", "result": "custom_output"}
```

### Webhook Integration

Set up webhook endpoints for external services:

```bash
# Register webhook URL with external service
https://your-domain.com/api/automation/webhook/order-events

# Automation will trigger when webhook receives matching events
```

### Monitoring and Observability

- Execution logs are streamed via SSE
- Job status tracking in Redis
- Comprehensive error handling and retry logic
- Performance metrics and timing

## Troubleshooting

### Common Issues

1. **Redis Connection**: Ensure Redis is properly configured
2. **API Keys**: Verify Google API key is valid
3. **Cron Expressions**: Use valid cron syntax
4. **Webhook URLs**: Ensure webhook endpoints are accessible

### Debug Mode

Enable debug mode for detailed logging:

```bash
DEBUG=true LOG_LEVEL=DEBUG uvicorn main:app --reload
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## License

This project is licensed under the MIT License.
