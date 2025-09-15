"""HTTP server for health checks and monitoring."""

import asyncio
from contextlib import asynccontextmanager
from typing import Dict, Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
import uvicorn

from src.utils.config import Config
from src.utils.health import HealthChecker
from src.utils.logging import get_logger

logger = get_logger(__name__)

# Global health checker instance
health_checker: HealthChecker = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    global health_checker
    
    # Startup
    health_checker = HealthChecker()
    logger.info("Health check server started")
    
    yield
    
    # Shutdown
    logger.info("Health check server stopped")


# Create FastAPI app
app = FastAPI(
    title="NCSA-DR Health Check",
    description="Health check endpoint for NCSA-DR Daily Recap Bot",
    version="0.1.0",
    lifespan=lifespan
)


@app.get("/healthz")
async def health_check() -> Dict[str, Any]:
    """Health check endpoint.
    
    Returns:
        Health status
    """
    try:
        if health_checker is None:
            raise HTTPException(status_code=503, detail="Health checker not initialized")
        
        health_status = await health_checker.check_health()
        
        # Return appropriate HTTP status code
        if health_status["status"] == "healthy":
            return JSONResponse(content=health_status, status_code=200)
        else:
            return JSONResponse(content=health_status, status_code=503)
            
    except Exception as e:
        logger.error("Health check failed", error=str(e))
        return JSONResponse(
            content={
                "status": "error",
                "message": str(e),
                "timestamp": "2024-01-01T00:00:00Z"
            },
            status_code=500
        )


@app.get("/status")
async def status() -> Dict[str, Any]:
    """Simple status endpoint.
    
    Returns:
        Basic status information
    """
    try:
        if health_checker is None:
            return JSONResponse(
                content={"status": "not_ready"},
                status_code=503
            )
        
        status_summary = health_checker.get_status_summary()
        return JSONResponse(content=status_summary, status_code=200)
        
    except Exception as e:
        logger.error("Status check failed", error=str(e))
        return JSONResponse(
            content={"status": "error", "message": str(e)},
            status_code=500
        )


@app.get("/")
async def root() -> Dict[str, str]:
    """Root endpoint.
    
    Returns:
        Basic information
    """
    return {
        "service": "NCSA-DR Daily Recap Bot",
        "version": "0.1.0",
        "status": "running"
    }


def start_health_server(port: int = 8080) -> None:
    """Start the health check server.
    
    Args:
        port: Port to run the server on
    """
    config = uvicorn.Config(
        app=app,
        host="0.0.0.0",
        port=port,
        log_level="info",
        access_log=False
    )
    
    server = uvicorn.Server(config)
    
    logger.info("Starting health check server", port=port)
    
    # Run server in background
    asyncio.create_task(server.serve())


async def run_health_server(port: int = 8080) -> None:
    """Run the health check server.
    
    Args:
        port: Port to run the server on
    """
    config = uvicorn.Config(
        app=app,
        host="0.0.0.0",
        port=port,
        log_level="info",
        access_log=False
    )
    
    server = uvicorn.Server(config)
    
    logger.info("Starting health check server", port=port)
    await server.serve()


if __name__ == "__main__":
    import sys
    
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    asyncio.run(run_health_server(port))
