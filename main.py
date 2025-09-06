from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from api.agent import router as agent_router
from api.stream import router as stream_router
from api.automation import router as automation_router
from config import config
from automations.agent_runner import automation_runner
from automations.queue_manager import automation_worker
from automations.scheduler import automation_scheduler
from shared.cache import cache_manager
import logging

# Configure logging
logging.basicConfig(level=getattr(logging, config.LOG_LEVEL))
logger = logging.getLogger(__name__)

app = FastAPI(
    title="VaraOS AI Services",
    description="AI microservices for VaraOS platform with comprehensive automation system",
    version="2.0.0"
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
    """Validate configuration and start automation services on startup"""
    missing_config = config.validate()
    if missing_config:
        logger.warning(f"Missing configuration: {missing_config}")
        logger.warning("Some features may not work properly without proper configuration")
    else:
        logger.info("Configuration validated successfully")
    
    # Start automation services
    try:
        # Start automation runner (legacy)
        if automation_runner.agents_available:
            await automation_runner.start()
            logger.info("Legacy automation runner started successfully")
        else:
            logger.warning("Legacy automation runner not started - agents not available")
        
        # Start new automation worker
        await automation_worker.start(num_workers=3)
        logger.info("Automation worker started successfully")
        
        # Start automation scheduler
        await automation_scheduler.start()
        logger.info("Automation scheduler started successfully")
        
    except Exception as e:
        logger.error(f"Failed to start automation services: {e}")

# Shutdown event
@app.on_event("shutdown")
async def shutdown_event():
    """Stop automation services on shutdown"""
    try:
        # Stop automation scheduler
        await automation_scheduler.stop()
        logger.info("Automation scheduler stopped")
        
        # Stop automation worker
        await automation_worker.stop()
        logger.info("Automation worker stopped")
        
        # Stop legacy automation runner
        await automation_runner.stop()
        logger.info("Legacy automation runner stopped")
        
    except Exception as e:
        logger.error(f"Error stopping automation services: {e}")
