from fastapi import APIRouter
from fastapi.responses import StreamingResponse

router = APIRouter()

async def token_stream():
    yield "Starting stream...\n"
    # Simulate streaming tokens
    for i in range(5):
        yield f"Token {i}\n"

@router.post("/")
async def stream_agent():
    return StreamingResponse(token_stream(), media_type="text/event-stream")
