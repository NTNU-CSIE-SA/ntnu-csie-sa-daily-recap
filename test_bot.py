#!/usr/bin/env python3
"""Test script for NCSA-DR Daily Recap Bot."""

import asyncio
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.utils.config import Config
from src.utils.logging import get_logger, setup_logging

# Set up logging
setup_logging()
logger = get_logger(__name__)


async def test_configuration():
    """Test configuration validation."""
    try:
        Config.validate()
        logger.info("✅ Configuration validation passed")
        return True
    except Exception as e:
        logger.error(f"❌ Configuration validation failed: {e}")
        return False


async def test_imports():
    """Test all module imports."""
    try:
        # Test core modules
        from src.bot.main import bot
        from src.schedule.daily import DailyScheduler
        from src.ingest.fetch import MessageFetcher
        from src.ingest.preprocess import MessagePreprocessor
        from src.llm.gemini import GeminiSummarizer
        from src.utils.format import SummaryFormatter
        from src.utils.health import HealthChecker
        from src.utils.privacy import PrivacyManager
        
        logger.info("✅ All module imports successful")
        return True
    except Exception as e:
        logger.error(f"❌ Import failed: {e}")
        return False


async def test_health_check():
    """Test health check functionality."""
    try:
        from src.utils.health import HealthChecker
        health_checker = HealthChecker()
        health_status = await health_checker.check_health()
        
        if health_status["status"] == "healthy":
            logger.info("✅ Health check passed")
            return True
        else:
            logger.warning(f"⚠️ Health check status: {health_status['status']}")
            return False
    except Exception as e:
        logger.error(f"❌ Health check failed: {e}")
        return False


async def test_message_preprocessing():
    """Test message preprocessing."""
    try:
        from src.ingest.preprocess import MessagePreprocessor
        
        preprocessor = MessagePreprocessor()
        
        # Test with sample messages
        sample_messages = [
            {
                "content": "Hello world! This is a test message.",
                "author": {"name": "testuser", "display_name": "Test User"},
                "timestamp": "2024-12-19T10:00:00Z",
                "channel": "general",
            }
        ]
        
        processed = preprocessor.preprocess_messages(sample_messages)
        chunks = preprocessor.chunk_messages(processed, max_tokens_per_chunk=100)
        
        logger.info(f"✅ Message preprocessing successful: {len(processed)} messages, {len(chunks)} chunks")
        return True
    except Exception as e:
        logger.error(f"❌ Message preprocessing failed: {e}")
        return False


async def main():
    """Run all tests."""
    logger.info("🧪 Starting NCSA-DR Bot tests...")
    
    tests = [
        ("Configuration", test_configuration),
        ("Imports", test_imports),
        ("Health Check", test_health_check),
        ("Message Preprocessing", test_message_preprocessing),
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        logger.info(f"Running {test_name} test...")
        try:
            result = await test_func()
            if result:
                passed += 1
        except Exception as e:
            logger.error(f"❌ {test_name} test failed with exception: {e}")
    
    logger.info(f"🏁 Tests completed: {passed}/{total} passed")
    
    if passed == total:
        logger.info("🎉 All tests passed! Bot is ready for deployment.")
        return 0
    else:
        logger.error("❌ Some tests failed. Please check the errors above.")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
