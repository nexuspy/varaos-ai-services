from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from api.agent import router as agent_router
from api.stream import router as stream_router
from api.automation import router as automation_router
from api.title_generator import router as title_generator_router
from api.wrapper import router as wrapper_router
from config import config
from shared.cache import cache_manager
import logging
# -------------------------------------------------
# Configure Logging
# -------------------------------------------------
logging.basicConfig(level=getattr(logging, config.LOG_LEVEL))
logger = logging.getLogger(__name__)

# -------------------------------------------------
# FastAPI Application
# -------------------------------------------------
app = FastAPI(
    title="VaraOS AI Microservices",
    description="Handles AI interactions, automation draft generation, and real-time streaming for VaraOS platform.",
    version="2.0.0",
)

# -------------------------------------------------
# Middleware Configuration
# -------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 🔸 TODO: Restrict to specific domains in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -------------------------------------------------
# Health & System Endpoints
# -------------------------------------------------

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    missing_config = config.validate()
    if missing_config:
        raise HTTPException(
            status_code=503,
            detail=f"Service unhealthy - Missing configuration: {', '.join(missing_config)}",
        )
    return {"status": "healthy", "service": "VaraOS AI Microservices"}


@app.get("/config/status")
async def config_status():
    """Get configuration validation result"""
    missing = config.validate()
    return {
        "status": "ok" if not missing else "missing_config",
        "missing_keys": missing,
        "message": config.get_missing_config_message(),
    }


@app.get("/cache/status")
async def cache_status():
    """Return Redis connection status and cache info"""
    return cache_manager.get_cache_status()


@app.get("/redis/config")
async def redis_config():
    """Return Redis config details (for debugging only)"""
    return {
        "redis_info": config.get_redis_info(),
        "cache_status": cache_manager.get_cache_status(),
        "recommendation": "Use Upstash Redis or AWS ElastiCache for production setups.",
    }


# -------------------------------------------------
# API Routers
# -------------------------------------------------
app.include_router(agent_router, prefix="/api/agent", tags=["Agent"])
app.include_router(stream_router, prefix="/api/stream", tags=["Streaming"])
app.include_router(automation_router, prefix="/api/automation", tags=["Automation Builder"])
app.include_router(title_generator_router, prefix="/api/title", tags=["Title Generator"])
app.include_router(wrapper_router, prefix="/api/wrapper", tags=["Smart Wrapper"])
# -------------------------------------------------
# Startup & Shutdown
# -------------------------------------------------

@app.on_event("startup")
async def startup_event():
    """App startup initialization"""
    missing_config = config.validate()
    if missing_config:
        logger.warning(f"Missing configuration keys: {missing_config}")
        logger.warning("⚠️ Some AI or cache features may not function properly.")
    else:
        logger.info("✅ Configuration validated successfully")

    # Initialize cache connection
    try:
        await cache_manager.initialize()
        logger.info("Cache manager initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize cache: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup and close resources on shutdown"""
    try:
        await cache_manager.close()
        logger.info("Cache connection closed successfully")
    except Exception as e:
        logger.error(f"Error closing cache manager: {e}")
