from fastapi import FastAPI
from api.agent import router as agent_router
from api.stream import router as stream_router

app = FastAPI()

app.include_router(agent_router, prefix="/api/agent")
app.include_router(stream_router, prefix="/api/stream")
