"""Tests for message ingestion module."""

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.ingest.fetch import MessageFetcher
from src.ingest.preprocess import MessagePreprocessor


class TestMessageFetcher:
    """Test cases for MessageFetcher class."""

    @pytest.fixture
    def mock_bot(self):
        """Mock Discord bot for testing."""
        bot = MagicMock()
        bot.get_guild.return_value = MagicMock()
        return bot

    @pytest.fixture
    def fetcher(self, mock_bot):
        """Create MessageFetcher instance for testing."""
        return MessageFetcher(mock_bot)

    def test_init(self, mock_bot):
        """Test MessageFetcher initialization."""
        fetcher = MessageFetcher(mock_bot)
        assert fetcher.bot == mock_bot
        assert fetcher.config is not None

    @pytest.mark.asyncio
    async def test_fetch_messages_for_date(self, fetcher, sample_messages, temp_data_dir):
        """Test fetching messages for a specific date."""
        # Mock the guild and channels
        mock_guild = MagicMock()
        mock_channel = MagicMock()
        mock_channel.name = "general"
        mock_channel.text_channels = [mock_channel]
        
        fetcher.bot.get_guild.return_value = mock_guild
        
        # Mock channel history
        mock_channel.history.return_value.__aiter__.return_value = []
        
        # Mock the _fetch_channel_messages method
        with patch.object(fetcher, '_fetch_channel_messages', return_value=sample_messages):
            with patch.object(fetcher, '_get_monitored_channels', return_value=[mock_channel]):
                from datetime import datetime, timezone
                target_date = datetime(2024, 12, 19, tzinfo=timezone.utc)
                
                result = await fetcher.fetch_messages_for_date(target_date, temp_data_dir)
                
                assert result.exists()
                assert result.name == "messages.jsonl"
                
                # Verify file contents
                with open(result, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                    assert len(lines) == len(sample_messages)
                    
                    for i, line in enumerate(lines):
                        message = json.loads(line)
                        assert message["id"] == sample_messages[i]["id"]

    def test_process_message(self, fetcher, mock_discord_message):
        """Test message processing."""
        result = await fetcher._process_message(mock_discord_message)
        
        assert result is not None
        assert result["id"] == mock_discord_message.id
        assert result["channel"] == mock_discord_message.channel.name
        assert result["author"]["name"] == mock_discord_message.author.name
        assert result["content"] == mock_discord_message.content

    def test_process_message_empty_content(self, fetcher):
        """Test processing message with empty content."""
        mock_message = MagicMock()
        mock_message.content = ""
        mock_message.attachments = []
        mock_message.embeds = []
        mock_message.author.bot = False
        mock_message.author.name = "testuser"
        mock_message.author.display_name = "Test User"
        mock_message.author.id = 123
        mock_message.channel.name = "general"
        mock_message.channel.id = 456
        mock_message.created_at = MagicMock()
        mock_message.created_at.isoformat.return_value = "2024-12-19T10:00:00Z"
        mock_message.edited_at = None
        mock_message.mentions = []
        mock_message.role_mentions = []
        mock_message.channel_mentions = []
        mock_message.reactions = []
        mock_message.pinned = False
        mock_message.reference = None
        
        result = await fetcher._process_message(mock_message)
        assert result is None


class TestMessagePreprocessor:
    """Test cases for MessagePreprocessor class."""

    @pytest.fixture
    def preprocessor(self):
        """Create MessagePreprocessor instance for testing."""
        return MessagePreprocessor()

    def test_init(self, preprocessor):
        """Test MessagePreprocessor initialization."""
        assert preprocessor.config is not None
        assert preprocessor.encoding is not None

    def test_preprocess_messages(self, preprocessor, sample_messages):
        """Test message preprocessing."""
        result = preprocessor.preprocess_messages(sample_messages)
        
        assert len(result) == len(sample_messages)
        assert all("content" in msg for msg in result)
        assert all("author" in msg for msg in result)

    def test_deduplicate_messages(self, preprocessor):
        """Test message deduplication."""
        # Create duplicate messages
        messages = [
            {
                "content": "Hello world",
                "author": {"id": "123"},
                "timestamp": "2024-12-19T10:00:00Z",
            },
            {
                "content": "Hello world",
                "author": {"id": "123"},
                "timestamp": "2024-12-19T10:00:00Z",
            },
            {
                "content": "Different message",
                "author": {"id": "123"},
                "timestamp": "2024-12-19T10:00:00Z",
            },
        ]
        
        result = preprocessor._deduplicate_messages(messages)
        assert len(result) == 2

    def test_normalize_mentions(self, preprocessor):
        """Test mention normalization."""
        messages = [
            {
                "content": "Hello <@123456789> and <@&987654321> and <#555555555>",
                "author": {"name": "testuser"},
            }
        ]
        
        result = preprocessor._normalize_mentions(messages)
        assert "@123456789" in result[0]["content"]
        assert "@&987654321" in result[0]["content"]
        assert "#555555555" in result[0]["content"]

    def test_chunk_messages(self, preprocessor, sample_messages):
        """Test message chunking."""
        chunks = preprocessor.chunk_messages(sample_messages, max_tokens_per_chunk=100)
        
        assert len(chunks) > 0
        assert all("chunk_id" in chunk for chunk in chunks)
        assert all("messages" in chunk for chunk in chunks)
        assert all("token_count" in chunk for chunk in chunks)

    def test_count_tokens(self, preprocessor):
        """Test token counting."""
        text = "Hello world, this is a test message."
        token_count = preprocessor._count_tokens(text)
        assert token_count > 0

    def test_message_to_text(self, preprocessor, sample_messages):
        """Test message to text conversion."""
        message = sample_messages[0]
        text = preprocessor._message_to_text(message)
        
        assert isinstance(text, str)
        assert message["content"] in text
        assert message["author"]["display_name"] in text
