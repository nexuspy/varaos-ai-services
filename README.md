# VaraOS AI Services

AI microservices for the VaraOS platform built with FastAPI. This is a standalone Python-based backend service dedicated to running and managing advanced AI/LLM tasks, AI agent logic, LangChain workflows, and automations/triggers for business use cases.

## Architecture

```
ai-microservice/
├── api/                  # API endpoints
│   ├── agent.py         # Agent endpoints (/api/agent/*)
│   ├── stream.py        # Streaming endpoints (/api/stream/*)
│   └── automation.py    # Automation endpoints (/api/automation/*)
├── agents/               # Agent logic, wrappers for LLMs
│   └── gemini2_5_agent.py  # Gemini 2.5 Pro integration
├── langchain_chains/     # LangChain workflow modules
│   └── gemini_chain.py  # LangChain + Gemini with memory
├── automations/          # Background tasks/agent runners
│   └── agent_runner.py  # Scheduled automation system
├── shared/               # Common reusable code
│   ├── cache.py         # Redis/Upstash caching & rate limiting
│   └── auth.py          # Authentication & user management
├── models/               # Extra ML models, embeddings
├── main.py               # FastAPI app entry point
├── config.py             # Configuration management
├── requirements.txt      # Python dependencies
├── Dockerfile            # Containerization
└── README.md
```

## Configuration

### Environment Variables

Create a `.env` file in the root directory with the following variables:

```bash
# Required: API key for microservice authentication
MICROSERVICE_API_KEY=your_secure_api_key_here

# AI Service API Keys (required for AI functionality)
GOOGLE_API_KEY=your_google_ai_api_key_here

# Optional AI Service API Keys
OPENAI_API_KEY=your_openai_api_key_here
ANTHROPIC_API_KEY=your_anthropic_api_key_here

# Service Configuration (optional)
DEBUG=False
LOG_LEVEL=INFO
```

## API Endpoints

### Health & Configuration
- `GET /health` - Service health status
- `GET /config/status` - Configuration validation status

### Agent Service (`/api/agent`)
- `GET /` - Get agent service status
- `POST /gemini` - Run Gemini agent directly
- `POST /langchain` - Run Gemini through LangChain workflow
- `POST /chat` - Chat with agent (maintains conversation history)
- `GET /conversation/{id}` - Get cached conversation
- `GET /usage/{user_id}` - Get user token usage

### Streaming Service (`/api/stream`)
- `GET /` - Get streaming service status
- `POST /` - Start streaming AI response
- `POST /chat-stream` - Stream chat response with conversation history

### Automation Service (`/api/automation`)
- `GET /` - Get automation service status
- `POST /start` - Start automation runner
- `POST /stop` - Stop automation runner
- `POST /task` - Create automation task
- `GET /tasks` - Get all automation tasks
- `GET /task/{id}` - Get specific automation task
- `PUT /task/{id}` - Update automation task
- `DELETE /task/{id}` - Delete automation task
- `POST /task/{id}/enable` - Enable automation task
- `POST /task/{id}/disable` - Disable automation task
- `POST /task/{id}/run-now` - Run automation task immediately

## Main Flow & Under-the-Hood Logic

### a. API Endpoints
All endpoints require an internal `x-api-key` header—no direct public/unauthorized access.

**Examples:**
- `/api/agent/gemini`: Accepts a prompt, calls Gemini 2.5 Pro, returns output
- `/api/agent/langchain`: Passes prompt through LangChain workflow using Gemini
- `/api/stream/`: Streams real-time AI responses
- `/api/automation/`: Manages scheduled automation tasks

### b. Agents and Chains
- **`agents/gemini2_5_agent.py`**: Handles direct integration with Gemini's API for requests/streaming
- **`langchain_chains/gemini_chain.py`**: Combines Gemini access with memory, conversational history, and tool usage for advanced "agent" flows

### c. Caching (Redis/Upstash)
Used for:
- Caching token usage per user/request—rate limiting/quota control
- Caching conversation state for ongoing user-agent chats
- Queuing jobs for automations or background runners

### d. Automations/Agent Runners
Workers in `/automations/` monitor queues and trigger agent runs for scheduled/triggered automations (e.g., daily summary agent).

## Running the Service

1. **Install dependencies:**
```bash
pip install -r requirements.txt
```

2. **Set up environment variables in `.env` file**

3. **Run the service:**
```bash
uvicorn main:app --reload
```

4. **Access the API documentation at `http://localhost:8000/docs`**

## Features

### ✅ **Implemented:**
- Proper route handling for both GET and POST requests
- Configuration management and validation
- Health check endpoints
- CORS middleware
- Better error handling and logging
- **Real AI integration with Gemini 2.5 Pro**
- **LangChain workflows with memory**
- **Real-time streaming AI responses**
- **Authentication and rate limiting**
- **Caching system (Redis/Upstash)**
- **Automation system for scheduled tasks**
- **Conversation history and management**

### 🔄 **Ready for Production:**
- Authentication middleware
- Rate limiting
- Database integration (can be added)
- Additional AI model integrations
- Enhanced security features

## Security

- All endpoints require `x-api-key` header authentication
- Rate limiting per user
- User isolation and permissions
- No direct public access
- Server-to-server communication only

## Scaling

- Redis-based caching for performance
- Background automation runners
- Async/await throughout for high concurrency
- Containerized with Docker
- Ready for horizontal scaling 