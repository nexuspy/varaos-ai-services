from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from api.agent import router as agent_router
from api.stream import router as stream_router
from api.automation import router as automation_router
from config import config
from automations.agent_runner import automation_runner
from shared.cache import cache_manager
import logging

# Configure logging
logging.basicConfig(level=getattr(logging, config.LOG_LEVEL))
logger = logging.getLogger(__name__)

app = FastAPI(
    title="VaraOS AI Services",
    description="AI microservices for VaraOS platform",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure this properly for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    missing_config = config.validate()
    if missing_config:
        raise HTTPException(
            status_code=503, 
            detail=f"Service unhealthy - Missing configuration: {', '.join(missing_config)}"
        )
    return {"status": "healthy", "service": "VaraOS AI Services"}

# Configuration status endpoint
@app.get("/config/status")
async def config_status():
    """Get configuration status"""
    return {
        "status": "ok" if not config.validate() else "missing_config",
        "missing_keys": config.validate(),
        "message": config.get_missing_config_message()
    }

# Cache status endpoint
@app.get("/cache/status")
async def cache_status():
    """Get cache status and Redis connection info"""
    return cache_manager.get_cache_status()

# Redis configuration endpoint
@app.get("/redis/config")
async def redis_config():
    """Get Redis configuration information"""
    return {
        "redis_info": config.get_redis_info(),
        "cache_status": cache_manager.get_cache_status(),
        "recommendation": "Use Upstash Redis for serverless environments - free tier available!"
    }

# Include routers
app.include_router(agent_router, prefix="/api/agent", tags=["Agent"])
app.include_router(stream_router, prefix="/api/stream", tags=["Streaming"])
app.include_router(automation_router, prefix="/api/automation", tags=["Automation"])

# Startup event
@app.on_event("startup")
async def startup_event():
    """Validate configuration and start automation runner on startup"""
    missing_config = config.validate()
    if missing_config:
        logger.warning(f"Missing configuration: {missing_config}")
        logger.warning("Some features may not work properly without proper configuration")
    else:
        logger.info("Configuration validated successfully")
    
    # Start automation runner if agents are available
    try:
        if automation_runner.agents_available:
            await automation_runner.start()
            logger.info("Automation runner started successfully")
        else:
            logger.warning("Automation runner not started - agents not available")
    except Exception as e:
        logger.error(f"Failed to start automation runner: {e}")

# Shutdown event
@app.on_event("shutdown")
async def shutdown_event():
    """Stop automation runner on shutdown"""
    try:
        await automation_runner.stop()
        logger.info("Automation runner stopped")
    except Exception as e:
        logger.error(f"Error stopping automation runner: {e}")
