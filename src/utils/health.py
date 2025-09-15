"""Health check utilities for NCSA-DR Daily Recap."""

import asyncio
from datetime import datetime, timezone
from typing import Dict, Any

from src.utils.config import Config
from src.utils.logging import get_logger

logger = get_logger(__name__)


class HealthChecker:
    """Handles health check functionality."""

    def __init__(self) -> None:
        """Initialize the health checker."""
        self.config = Config()
        self.start_time = datetime.now(timezone.utc)

    async def check_health(self) -> Dict[str, Any]:
        """Perform comprehensive health check.
        
        Returns:
            Health status dictionary
        """
        logger.debug("Performing health check")
        
        health_status = {
            "status": "healthy",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "uptime_seconds": (datetime.now(timezone.utc) - self.start_time).total_seconds(),
            "version": "0.1.0",
            "checks": {}
        }
        
        # Check configuration
        config_status = await self._check_configuration()
        health_status["checks"]["configuration"] = config_status
        
        # Check Discord connection
        discord_status = await self._check_discord_connection()
        health_status["checks"]["discord"] = discord_status
        
        # Check Gemini API
        gemini_status = await self._check_gemini_api()
        health_status["checks"]["gemini"] = gemini_status
        
        # Check storage
        storage_status = await self._check_storage()
        health_status["checks"]["storage"] = storage_status
        
        # Determine overall status
        all_healthy = all(
            check.get("status") == "healthy" 
            for check in health_status["checks"].values()
        )
        
        if not all_healthy:
            health_status["status"] = "unhealthy"
        
        logger.info("Health check completed", 
                   status=health_status["status"],
                   checks=len(health_status["checks"]))
        
        return health_status

    async def _check_configuration(self) -> Dict[str, Any]:
        """Check configuration validity.
        
        Returns:
            Configuration check status
        """
        try:
            # Validate required configuration
            self.config.validate()
            
            return {
                "status": "healthy",
                "message": "Configuration is valid",
                "details": {
                    "guild_id": self.config.DISCORD_GUILD_ID,
                    "summary_channel_id": self.config.DISCORD_SUMMARY_CHANNEL_ID,
                    "gemini_model": self.config.GEMINI_MODEL,
                    "timezone": self.config.TZ,
                }
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "message": f"Configuration error: {str(e)}",
                "error": str(e)
            }

    async def _check_discord_connection(self) -> Dict[str, Any]:
        """Check Discord connection status.
        
        Returns:
            Discord connection check status
        """
        try:
            # This would need to be implemented with actual Discord bot instance
            # For now, we'll just check if the token is configured
            if not self.config.DISCORD_BOT_TOKEN:
                return {
                    "status": "unhealthy",
                    "message": "Discord bot token not configured"
                }
            
            return {
                "status": "healthy",
                "message": "Discord configuration is valid",
                "details": {
                    "token_configured": bool(self.config.DISCORD_BOT_TOKEN),
                    "guild_id": self.config.DISCORD_GUILD_ID,
                }
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "message": f"Discord connection error: {str(e)}",
                "error": str(e)
            }

    async def _check_gemini_api(self) -> Dict[str, Any]:
        """Check Gemini API availability.
        
        Returns:
            Gemini API check status
        """
        try:
            if not self.config.GEMINI_API_KEY:
                return {
                    "status": "unhealthy",
                    "message": "Gemini API key not configured"
                }
            
            # In a real implementation, you would test the API here
            # For now, we'll just check if the key is configured
            return {
                "status": "healthy",
                "message": "Gemini API configuration is valid",
                "details": {
                    "api_key_configured": bool(self.config.GEMINI_API_KEY),
                    "model": self.config.GEMINI_MODEL,
                }
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "message": f"Gemini API error: {str(e)}",
                "error": str(e)
            }

    async def _check_storage(self) -> Dict[str, Any]:
        """Check storage availability.
        
        Returns:
            Storage check status
        """
        try:
            from pathlib import Path
            
            # Check if data directory exists and is writable
            data_dir = Path("data")
            if not data_dir.exists():
                data_dir.mkdir(parents=True, exist_ok=True)
            
            # Check if logs directory exists and is writable
            logs_dir = Path("logs")
            if not logs_dir.exists():
                logs_dir.mkdir(parents=True, exist_ok=True)
            
            # Test write permissions
            test_file = data_dir / ".health_check"
            test_file.write_text("health check")
            test_file.unlink()
            
            return {
                "status": "healthy",
                "message": "Storage is accessible",
                "details": {
                    "data_dir": str(data_dir.absolute()),
                    "logs_dir": str(logs_dir.absolute()),
                    "writable": True,
                }
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "message": f"Storage error: {str(e)}",
                "error": str(e)
            }

    def get_uptime(self) -> float:
        """Get bot uptime in seconds.
        
        Returns:
            Uptime in seconds
        """
        return (datetime.now(timezone.utc) - self.start_time).total_seconds()

    def get_status_summary(self) -> Dict[str, Any]:
        """Get a summary of the current status.
        
        Returns:
            Status summary dictionary
        """
        return {
            "status": "running",
            "uptime_seconds": self.get_uptime(),
            "start_time": self.start_time.isoformat(),
            "version": "0.1.0",
        }
