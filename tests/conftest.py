"""Pytest configuration and fixtures for NCSA-DR Daily Recap."""

import json
import pytest
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List

from src.utils.config import Config


@pytest.fixture
def sample_messages() -> List[Dict[str, Any]]:
    """Sample messages for testing."""
    return [
        {
            "id": 123456789,
            "channel": "general",
            "channel_id": 987654321,
            "thread": None,
            "author": {
                "id": 111111111,
                "name": "testuser1",
                "display_name": "Test User 1",
                "bot": False,
            },
            "content": "Hello everyone! How's the project going?",
            "timestamp": "2024-12-19T10:00:00Z",
            "edited_timestamp": None,
            "attachments": [],
            "embeds": [],
            "mentions": [],
            "role_mentions": [],
            "channel_mentions": [],
            "reactions": [],
            "pinned": False,
            "reference": None,
        },
        {
            "id": 123456790,
            "channel": "general",
            "channel_id": 987654321,
            "thread": None,
            "author": {
                "id": 222222222,
                "name": "testuser2",
                "display_name": "Test User 2",
                "bot": False,
            },
            "content": "Great progress! We've completed the API integration.",
            "timestamp": "2024-12-19T10:05:00Z",
            "edited_timestamp": None,
            "attachments": [
                {
                    "filename": "api_docs.pdf",
                    "url": "https://example.com/api_docs.pdf",
                    "size": 1024000,
                    "content_type": "application/pdf",
                }
            ],
            "embeds": [],
            "mentions": ["testuser1"],
            "role_mentions": [],
            "channel_mentions": [],
            "reactions": [
                {"emoji": "👍", "count": 3},
                {"emoji": "🎉", "count": 1},
            ],
            "pinned": False,
            "reference": None,
        },
        {
            "id": 123456791,
            "channel": "tech",
            "channel_id": 987654322,
            "thread": {
                "name": "Bug Discussion",
                "id": 555555555,
                "parent_channel": "tech",
            },
            "author": {
                "id": 333333333,
                "name": "testuser3",
                "display_name": "Test User 3",
                "bot": False,
            },
            "content": "Found a bug in the authentication system. Need to fix it ASAP!",
            "timestamp": "2024-12-19T11:00:00Z",
            "edited_timestamp": None,
            "attachments": [],
            "embeds": [
                {
                    "title": "Bug Report",
                    "description": "Authentication fails for certain users",
                    "url": "https://github.com/example/repo/issues/123",
                    "color": 16711680,  # Red
                    "fields": [
                        {
                            "name": "Priority",
                            "value": "High",
                            "inline": True,
                        },
                        {
                            "name": "Status",
                            "value": "Open",
                            "inline": True,
                        },
                    ],
                }
            ],
            "mentions": ["testuser1", "testuser2"],
            "role_mentions": ["@admin"],
            "channel_mentions": ["#general"],
            "reactions": [
                {"emoji": "🐛", "count": 2},
                {"emoji": "🔧", "count": 1},
            ],
            "pinned": True,
            "reference": {
                "message_id": 123456789,
                "channel_id": 987654321,
            },
        },
    ]


@pytest.fixture
def sample_chunks() -> List[Dict[str, Any]]:
    """Sample message chunks for testing."""
    return [
        {
            "chunk_id": 0,
            "messages": [
                {
                    "id": 123456789,
                    "channel": "general",
                    "content": "Hello everyone! How's the project going?",
                    "author": {"name": "testuser1", "display_name": "Test User 1"},
                    "timestamp": "2024-12-19T10:00:00Z",
                }
            ],
            "token_count": 50,
            "channel_summary": {
                "channels": ["general"],
                "authors": ["testuser1"],
                "total_messages": 1,
                "messages_with_attachments": 0,
                "messages_with_embeds": 0,
                "time_range": {
                    "start": "2024-12-19T10:00:00Z",
                    "end": "2024-12-19T10:00:00Z",
                },
            },
        },
        {
            "chunk_id": 1,
            "messages": [
                {
                    "id": 123456790,
                    "channel": "general",
                    "content": "Great progress! We've completed the API integration.",
                    "author": {"name": "testuser2", "display_name": "Test User 2"},
                    "timestamp": "2024-12-19T10:05:00Z",
                }
            ],
            "token_count": 45,
            "channel_summary": {
                "channels": ["general"],
                "authors": ["testuser2"],
                "total_messages": 1,
                "messages_with_attachments": 1,
                "messages_with_embeds": 0,
                "time_range": {
                    "start": "2024-12-19T10:05:00Z",
                    "end": "2024-12-19T10:05:00Z",
                },
            },
        },
    ]


@pytest.fixture
def sample_chunk_summaries() -> List[Dict[str, Any]]:
    """Sample chunk summaries for testing."""
    return [
        {
            "chunk_id": 0,
            "summary": """
## 📊 頻道摘要：general

### 🔥 重點內容（Top 3-5）
1. 專案進度討論
2. 團隊成員互相詢問狀況

### 👥 關鍵參與者
- @testuser1: 發起討論
- @testuser2: 回報進度

### 🔗 重要連結
- 無

### ⚠️ 待辦事項
- [ ] 確認專案進度

### 💡 技術重點
- 無特殊技術討論
""",
            "channel_summary": {
                "channels": ["general"],
                "authors": ["testuser1", "testuser2"],
                "total_messages": 2,
                "messages_with_attachments": 1,
                "messages_with_embeds": 0,
            },
            "message_count": 2,
            "timestamp": "2024-12-19T15:00:00Z",
        },
    ]


@pytest.fixture
def sample_global_summary() -> str:
    """Sample global summary for testing."""
    return """
# 📅 每日總結 - 2024-12-19

## 🌟 今日重點

### 🎯 主要決議
1. 完成 API 整合
2. 發現認證系統問題需要修復

### 🔥 熱門討論
1. 專案進度討論
2. 技術問題解決

### 👥 活躍參與者
- @testuser1: 發起討論
- @testuser2: 回報進度
- @testuser3: 回報技術問題

## 📊 各頻道摘要

### general 頻道
- 專案進度討論
- API 整合完成

### tech 頻道
- 發現認證系統 bug
- 需要緊急修復

## ✅ 待辦事項

### 🚨 緊急待辦
- [ ] 修復認證系統 bug

### 📋 一般待辦
- [ ] 確認專案進度

## 🔗 重要連結

### 📚 技術資源
- https://github.com/example/repo/issues/123

### 📖 文件資源
- https://example.com/api_docs.pdf

## 💡 技術亮點

### 🛠️ 工具與技術
- API 整合完成
- 認證系統問題識別

### 🏗️ 架構與設計
- 無特殊架構討論
"""


@pytest.fixture
def temp_data_dir(tmp_path: Path) -> Path:
    """Create a temporary data directory for testing."""
    data_dir = tmp_path / "data" / "daily"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


@pytest.fixture
def temp_logs_dir(tmp_path: Path) -> Path:
    """Create a temporary logs directory for testing."""
    logs_dir = tmp_path / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    return logs_dir


@pytest.fixture
def mock_config():
    """Mock configuration for testing."""
    return {
        "DISCORD_BOT_TOKEN": "test_token",
        "DISCORD_GUILD_ID": "123456789",
        "DISCORD_SUMMARY_CHANNEL_ID": "987654321",
        "GEMINI_API_KEY": "test_api_key",
        "GEMINI_MODEL": "gemini-2.0-flash-exp",
        "CHANNEL_ALLOWLIST": "general,tech",
        "CHANNEL_DENYLIST": "spam",
        "USER_DENYLIST": "baduser",
        "TZ": "Asia/Taipei",
        "SUMMARY_TIME": "23:59",
        "STORE_RETENTION_DAYS": "30",
        "HEALTH_CHECK_PORT": "8080",
    }


@pytest.fixture
def mock_discord_message():
    """Mock Discord message for testing."""
    class MockAuthor:
        def __init__(self):
            self.id = 111111111
            self.name = "testuser"
            self.display_name = "Test User"
            self.bot = False

    class MockChannel:
        def __init__(self):
            self.name = "general"
            self.id = 987654321

    class MockMessage:
        def __init__(self):
            self.id = 123456789
            self.channel = MockChannel()
            self.author = MockAuthor()
            self.content = "Test message"
            self.created_at = datetime.now(timezone.utc)
            self.edited_at = None
            self.attachments = []
            self.embeds = []
            self.mentions = []
            self.role_mentions = []
            self.channel_mentions = []
            self.reactions = []
            self.pinned = False
            self.reference = None

    return MockMessage()


@pytest.fixture(autouse=True)
def setup_test_environment(monkeypatch, mock_config):
    """Set up test environment with mocked configuration."""
    for key, value in mock_config.items():
        monkeypatch.setenv(key, value)
