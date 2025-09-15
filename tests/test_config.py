"""Tests for configuration module."""

import os
import pytest
from unittest.mock import patch

from src.utils.config import Config


class TestConfig:
    """Test cases for Config class."""

    def test_default_values(self) -> None:
        """Test default configuration values."""
        assert Config.GEMINI_MODEL == "gemini-2.0-flash-exp"
        assert Config.MAX_TOKENS_PER_SUMMARY == 4000
        assert Config.TEMPERATURE == 0.7
        assert Config.TZ == "Asia/Taipei"
        assert Config.SUMMARY_TIME == "23:59"
        assert Config.STORE_RETENTION_DAYS == 30
        assert Config.HEALTH_CHECK_PORT == 8080

    def test_channel_allowlist_parsing(self) -> None:
        """Test channel allowlist parsing."""
        with patch.dict(os.environ, {"CHANNEL_ALLOWLIST": "channel1,channel2,channel3"}):
            config = Config()
            assert config.CHANNEL_ALLOWLIST == ["channel1", "channel2", "channel3"]

    def test_channel_allowlist_empty(self) -> None:
        """Test empty channel allowlist."""
        with patch.dict(os.environ, {"CHANNEL_ALLOWLIST": ""}):
            config = Config()
            assert config.CHANNEL_ALLOWLIST == []

    def test_channel_allowlist_with_spaces(self) -> None:
        """Test channel allowlist with spaces."""
        with patch.dict(os.environ, {"CHANNEL_ALLOWLIST": " channel1 , channel2 , channel3 "}):
            config = Config()
            assert config.CHANNEL_ALLOWLIST == ["channel1", "channel2", "channel3"]

    def test_get_channel_allowlist_none_when_empty(self) -> None:
        """Test get_channel_allowlist returns None when empty."""
        with patch.dict(os.environ, {"CHANNEL_ALLOWLIST": ""}):
            config = Config()
            assert config.get_channel_allowlist() is None

    def test_get_channel_allowlist_returns_list_when_not_empty(self) -> None:
        """Test get_channel_allowlist returns list when not empty."""
        with patch.dict(os.environ, {"CHANNEL_ALLOWLIST": "channel1,channel2"}):
            config = Config()
            assert config.get_channel_allowlist() == ["channel1", "channel2"]

    def test_validation_success(self) -> None:
        """Test successful configuration validation."""
        with patch.dict(os.environ, {
            "DISCORD_BOT_TOKEN": "test_token",
            "DISCORD_GUILD_ID": "123456789",
            "DISCORD_SUMMARY_CHANNEL_ID": "987654321",
            "GEMINI_API_KEY": "test_api_key",
        }):
            config = Config()
            # Should not raise an exception
            config.validate()

    def test_validation_missing_vars(self) -> None:
        """Test configuration validation with missing variables."""
        with patch.dict(os.environ, {}, clear=True):
            config = Config()
            with pytest.raises(ValueError, match="Missing required environment variables"):
                config.validate()

    def test_validation_missing_specific_var(self) -> None:
        """Test configuration validation with specific missing variable."""
        with patch.dict(os.environ, {
            "DISCORD_BOT_TOKEN": "test_token",
            "DISCORD_GUILD_ID": "123456789",
            "DISCORD_SUMMARY_CHANNEL_ID": "987654321",
            # Missing GEMINI_API_KEY
        }):
            config = Config()
            with pytest.raises(ValueError, match="Missing required environment variables"):
                config.validate()
