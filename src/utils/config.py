"""Configuration management for NCSA-DR Daily Recap."""

import os
from typing import List, Optional

from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class Config:
    """Configuration class for the application."""

    # Discord Configuration
    DISCORD_BOT_TOKEN: str = os.getenv("DISCORD_BOT_TOKEN", "")
    DISCORD_GUILD_ID: int = int(os.getenv("DISCORD_GUILD_ID", "0"))
    DISCORD_SUMMARY_CHANNEL_ID: int = int(os.getenv("DISCORD_SUMMARY_CHANNEL_ID", "0"))

    # Channel Configuration
    CHANNEL_ALLOWLIST: List[str] = [
        channel.strip()
        for channel in os.getenv("CHANNEL_ALLOWLIST", "").split(",")
        if channel.strip()
    ]
    CHANNEL_DENYLIST: List[str] = [
        channel.strip()
        for channel in os.getenv("CHANNEL_DENYLIST", "").split(",")
        if channel.strip()
    ]
    
    # Channel ID Configuration (preferred over names)
    CHANNEL_ALLOWLIST_IDS: List[int] = [
        int(channel_id.strip())
        for channel_id in os.getenv("CHANNEL_ALLOWLIST_IDS", "").split(",")
        if channel_id.strip() and channel_id.strip().isdigit()
    ]
    CHANNEL_DENYLIST_IDS: List[int] = [
        int(channel_id.strip())
        for channel_id in os.getenv("CHANNEL_DENYLIST_IDS", "").split(",")
        if channel_id.strip() and channel_id.strip().isdigit()
    ]

    # User Configuration
    USER_DENYLIST: List[str] = [
        user.strip()
        for user in os.getenv("USER_DENYLIST", "").split(",")
        if user.strip()
    ]

    # Gemini AI Configuration
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash-exp")
    MAX_TOKENS_PER_SUMMARY: int = int(os.getenv("MAX_TOKENS_PER_SUMMARY", "4000"))
    TEMPERATURE: float = float(os.getenv("TEMPERATURE", "0.7"))

    # Schedule Configuration
    TZ: str = os.getenv("TZ", "Asia/Taipei")
    SUMMARY_TIME: str = os.getenv("SUMMARY_TIME", "23:59")

    # Storage Configuration
    STORE_RETENTION_DAYS: int = int(os.getenv("STORE_RETENTION_DAYS", "30"))

    # Health Check
    HEALTH_CHECK_PORT: int = int(os.getenv("HEALTH_CHECK_PORT", "8080"))

    @classmethod
    def validate(cls) -> None:
        """Validate required configuration."""
        required_vars = [
            "DISCORD_BOT_TOKEN",
            "DISCORD_GUILD_ID",
            "DISCORD_SUMMARY_CHANNEL_ID",
            "GEMINI_API_KEY",
        ]

        missing_vars = []
        for var in required_vars:
            if not getattr(cls, var):
                missing_vars.append(var)

        if missing_vars:
            raise ValueError(f"Missing required environment variables: {', '.join(missing_vars)}")

    @classmethod
    def get_channel_allowlist(cls) -> Optional[List[str]]:
        """Get channel allowlist, return None if empty (monitor all channels)."""
        return cls.CHANNEL_ALLOWLIST if cls.CHANNEL_ALLOWLIST else None
    
    @classmethod
    def get_channel_allowlist_ids(cls) -> Optional[List[int]]:
        """Get channel allowlist IDs, return None if empty (monitor all channels)."""
        return cls.CHANNEL_ALLOWLIST_IDS if cls.CHANNEL_ALLOWLIST_IDS else None
    
    @classmethod
    def get_channel_denylist_ids(cls) -> List[int]:
        """Get channel denylist IDs."""
        return cls.CHANNEL_DENYLIST_IDS
    
    @classmethod
    def get_channel_denylist(cls) -> List[str]:
        """Get channel denylist names."""
        return cls.CHANNEL_DENYLIST
    
    @classmethod
    def get_user_denylist(cls) -> List[str]:
        """Get user denylist."""
        return cls.USER_DENYLIST
