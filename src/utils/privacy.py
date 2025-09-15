"""Privacy and compliance utilities for NCSA-DR Daily Recap."""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Set

from src.utils.config import Config
from src.utils.logging import get_logger

logger = get_logger(__name__)


class PrivacyManager:
    """Handles privacy and compliance features."""

    def __init__(self) -> None:
        """Initialize the privacy manager."""
        self.config = Config()
        self.retention_days = self.config.STORE_RETENTION_DAYS

    def filter_messages_by_privacy(
        self, 
        messages: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Filter messages based on privacy settings.
        
        Args:
            messages: List of message dictionaries
            
        Returns:
            Filtered messages
        """
        logger.info("Applying privacy filters", message_count=len(messages))
        
        filtered_messages = []
        for message in messages:
            # Check if message should be filtered
            if self._should_filter_message(message):
                continue
            
            # Apply privacy transformations
            filtered_message = self._apply_privacy_transformations(message)
            filtered_messages.append(filtered_message)
        
        logger.info("Privacy filtering completed", 
                   original_count=len(messages),
                   filtered_count=len(filtered_messages))
        
        return filtered_messages

    def _should_filter_message(self, message: Dict[str, Any]) -> bool:
        """Check if a message should be filtered out.
        
        Args:
            message: Message dictionary
            
        Returns:
            True if message should be filtered
        """
        # Check channel denylist
        channel = message.get("channel", "")
        if channel in self.config.CHANNEL_DENYLIST:
            return True
        
        # Check user denylist
        author = message.get("author", {})
        author_name = author.get("name", "")
        if author_name in self.config.USER_DENYLIST:
            return True
        
        # Check for deleted messages
        if message.get("deleted", False):
            return True
        
        return False

    def _apply_privacy_transformations(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Apply privacy transformations to a message.
        
        Args:
            message: Message dictionary
            
        Returns:
            Transformed message
        """
        # Create a copy to avoid modifying the original
        transformed = message.copy()
        
        # Anonymize user information if needed
        author = transformed.get("author", {})
        if self._should_anonymize_user(author):
            author["name"] = "匿名用戶"
            author["display_name"] = "匿名用戶"
            author["id"] = "anonymous"
        
        # Remove sensitive content
        content = transformed.get("content", "")
        if self._contains_sensitive_content(content):
            transformed["content"] = "[敏感內容已移除]"
        
        # Remove personal information from attachments
        attachments = transformed.get("attachments", [])
        for attachment in attachments:
            if self._is_sensitive_attachment(attachment):
                attachment["filename"] = "[敏感檔案]"
                attachment["url"] = ""
        
        return transformed

    def _should_anonymize_user(self, author: Dict[str, Any]) -> bool:
        """Check if user information should be anonymized.
        
        Args:
            author: Author information
            
        Returns:
            True if user should be anonymized
        """
        # Add logic for user anonymization based on your privacy requirements
        # For example, anonymize users who are not in the allowlist
        return False

    def _contains_sensitive_content(self, content: str) -> bool:
        """Check if content contains sensitive information.
        
        Args:
            content: Message content
            
        Returns:
            True if content is sensitive
        """
        # Add logic to detect sensitive content
        # This could include patterns for personal information, passwords, etc.
        sensitive_patterns = [
            r"\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b",  # Credit card numbers
            r"\b\d{3}-\d{2}-\d{4}\b",  # SSN
            r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",  # Email addresses
        ]
        
        import re
        for pattern in sensitive_patterns:
            if re.search(pattern, content):
                return True
        
        return False

    def _is_sensitive_attachment(self, attachment: Dict[str, Any]) -> bool:
        """Check if attachment is sensitive.
        
        Args:
            attachment: Attachment information
            
        Returns:
            True if attachment is sensitive
        """
        filename = attachment.get("filename", "").lower()
        sensitive_extensions = [".key", ".pem", ".p12", ".pfx", ".crt", ".cer"]
        
        return any(filename.endswith(ext) for ext in sensitive_extensions)

    def cleanup_old_data(self) -> int:
        """Clean up old data based on retention policy.
        
        Returns:
            Number of files cleaned up
        """
        logger.info("Starting data cleanup", retention_days=self.retention_days)
        
        data_dir = Path("data/daily")
        if not data_dir.exists():
            return 0
        
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=self.retention_days)
        cleaned_count = 0
        
        for date_dir in data_dir.iterdir():
            if not date_dir.is_dir():
                continue
            
            try:
                # Parse date from directory name
                dir_date = datetime.strptime(date_dir.name, "%Y-%m-%d").replace(tzinfo=timezone.utc)
                
                if dir_date < cutoff_date:
                    # Remove old directory
                    import shutil
                    shutil.rmtree(date_dir)
                    cleaned_count += 1
                    logger.info("Cleaned up old data", date=dir_date.isoformat())
                    
            except ValueError:
                # Skip directories that don't match date format
                continue
        
        logger.info("Data cleanup completed", cleaned_count=cleaned_count)
        return cleaned_count

    def get_data_retention_info(self) -> Dict[str, Any]:
        """Get information about data retention.
        
        Returns:
            Data retention information
        """
        data_dir = Path("data/daily")
        if not data_dir.exists():
            return {
                "retention_days": self.retention_days,
                "total_directories": 0,
                "oldest_data": None,
                "newest_data": None,
            }
        
        directories = []
        for date_dir in data_dir.iterdir():
            if date_dir.is_dir():
                try:
                    dir_date = datetime.strptime(date_dir.name, "%Y-%m-%d").replace(tzinfo=timezone.utc)
                    directories.append((dir_date, date_dir))
                except ValueError:
                    continue
        
        if not directories:
            return {
                "retention_days": self.retention_days,
                "total_directories": 0,
                "oldest_data": None,
                "newest_data": None,
            }
        
        directories.sort(key=lambda x: x[0])
        oldest_data = directories[0][0]
        newest_data = directories[-1][0]
        
        return {
            "retention_days": self.retention_days,
            "total_directories": len(directories),
            "oldest_data": oldest_data.isoformat(),
            "newest_data": newest_data.isoformat(),
        }

    def mark_message_as_deleted(self, message_id: int, reason: str = "deleted") -> None:
        """Mark a message as deleted for compliance.
        
        Args:
            message_id: Message ID to mark as deleted
            reason: Reason for deletion
        """
        # This would typically update a database or file
        # For now, we'll just log it
        logger.info("Message marked as deleted", 
                   message_id=message_id, 
                   reason=reason)

    def get_privacy_report(self) -> Dict[str, Any]:
        """Generate a privacy compliance report.
        
        Returns:
            Privacy report
        """
        retention_info = self.get_data_retention_info()
        
        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "retention_policy": {
                "retention_days": self.retention_days,
                "data_retention_info": retention_info,
            },
            "filtering": {
                "channel_denylist": self.config.CHANNEL_DENYLIST,
                "user_denylist": self.config.USER_DENYLIST,
            },
            "compliance": {
                "data_cleanup_enabled": True,
                "privacy_filtering_enabled": True,
                "sensitive_content_detection": True,
            }
        }
