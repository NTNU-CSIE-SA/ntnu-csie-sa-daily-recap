"""Markdown formatting utilities for summaries."""

import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Set

from src.utils.logging import get_logger

logger = get_logger(__name__)


class SummaryFormatter:
    """Handles formatting of summaries into Markdown."""

    def __init__(self) -> None:
        """Initialize the summary formatter."""
        self.url_pattern = re.compile(r"https?://[^\s]+")
        self.mention_pattern = re.compile(r"@(\w+)")
        self.discord_mention_pattern = re.compile(r"<@!?(\d+)>")

    def format_summary(
        self, 
        global_summary: str, 
        date: datetime, 
        metadata: Dict[str, Any]
    ) -> str:
        """Format global summary into final Markdown.
        
        Args:
            global_summary: Raw global summary from LLM
            date: Target date
            metadata: Additional metadata
            
        Returns:
            Formatted Markdown summary
        """
        logger.info("Formatting summary", date=date.strftime("%Y-%m-%d"))
        
        # Clean and format the summary
        formatted_summary = self._clean_summary(global_summary)
        
        # Add metadata header
        header = self._create_header(date, metadata)
        
        # Process links and mentions
        processed_summary = self._process_links_and_mentions(formatted_summary)
        
        # Combine header and summary
        final_summary = f"{header}\n\n{processed_summary}"
        
        logger.info("Summary formatting completed")
        return final_summary

    def save_summary(
        self, 
        summary: str, 
        date: datetime, 
        output_dir: Path
    ) -> Path:
        """Save formatted summary to file.
        
        Args:
            summary: Formatted summary text
            date: Target date
            output_dir: Output directory
            
        Returns:
            Path to saved summary file
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        summary_file = output_dir / "summary.md"
        
        summary_file.write_text(summary, encoding="utf-8")
        
        logger.info("Summary saved", file_path=str(summary_file))
        return summary_file

    def _create_header(self, date: datetime, metadata: Dict[str, Any]) -> str:
        """Create summary header with metadata.
        
        Args:
            date: Target date
            metadata: Summary metadata
            
        Returns:
            Formatted header
        """
        date_str = date.strftime("%Y年%m月%d日")
        weekday = self._get_chinese_weekday(date.weekday())
        
        header = f"""# 📅 每日總結 - {date_str} ({weekday})

## 📊 統計資訊
- **生成時間**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} (UTC+8)
- **總頻道數**: {metadata.get('channel_count', 'N/A')}
- **總訊息數**: {metadata.get('total_messages', 'N/A')}
- **處理時間**: {metadata.get('processing_time', 'N/A')} 秒

---
"""
        return header

    def _get_chinese_weekday(self, weekday: int) -> str:
        """Get Chinese weekday name.
        
        Args:
            weekday: Weekday number (0=Monday, 6=Sunday)
            
        Returns:
            Chinese weekday name
        """
        weekdays = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
        return weekdays[weekday]

    def _clean_summary(self, summary: str) -> str:
        """Clean and normalize summary text.
        
        Args:
            summary: Raw summary text
            
        Returns:
            Cleaned summary text
        """
        # Remove excessive whitespace
        summary = re.sub(r"\n\s*\n\s*\n", "\n\n", summary)
        
        # Fix title formatting (add space before #)
        summary = re.sub(r"---#", "--- #", summary)
        
        # Ensure headers start at beginning of line
        summary = re.sub(r"^(\s*)(#{1,6}\s)", r"\2", summary, flags=re.MULTILINE)
        
        # Remove Markdown code blocks
        summary = re.sub(r"```markdown\s*\n?", "", summary)
        summary = re.sub(r"```\s*$", "", summary, flags=re.MULTILINE)
        
        # Fix double link formatting
        summary = re.sub(r"\[([^\]]+)\]\(\[([^\]]+)\]\([^)]+\)\)", r"[\1](\2)", summary)
        
        # Normalize bullet points
        summary = re.sub(r"^\s*[-*]\s+", "- ", summary, flags=re.MULTILINE)
        
        # Normalize numbered lists
        summary = re.sub(r"^\s*\d+\.\s+", "1. ", summary, flags=re.MULTILINE)
        
        # Remove empty lines at the beginning and end
        summary = summary.strip()
        
        return summary

    def _process_links_and_mentions(self, text: str) -> str:
        """Process links and mentions in the text.
        
        Args:
            text: Text to process
            
        Returns:
            Processed text
        """
        # Process Discord mentions - convert to display names
        def replace_discord_mention(match):
            user_id = match.group(1)
            # For now, just remove the mention format
            # In a real implementation, you'd look up the user's display name
            return f"用戶{user_id}"
        
        text = self.discord_mention_pattern.sub(replace_discord_mention, text)
        
        # Process @mentions - display as display name instead of @mention
        def replace_mention(match):
            username = match.group(1)
            # Remove @ symbol and just show the username as display name
            return username
        
        text = self.mention_pattern.sub(replace_mention, text)
        
        # Process URLs - make them clickable (avoid double processing)
        def replace_url(match):
            url = match.group(0)
            # Check if already formatted as markdown link
            if f"[{url}]" in text or f"]({url})" in text:
                return url
            return f"[{url}]({url})"
        
        text = self.url_pattern.sub(replace_url, text)
        
        return text

    def extract_links(self, text: str) -> Set[str]:
        """Extract all links from text.
        
        Args:
            text: Text to extract links from
            
        Returns:
            Set of unique links
        """
        links = set()
        for match in self.url_pattern.finditer(text):
            links.add(match.group(0))
        return links

    def extract_mentions(self, text: str) -> Set[str]:
        """Extract all mentions from text.
        
        Args:
            text: Text to extract mentions from
            
        Returns:
            Set of unique mentions
        """
        mentions = set()
        for match in self.mention_pattern.finditer(text):
            mentions.add(f"@{match.group(1)}")
        return mentions

    def create_summary_metadata(
        self, 
        chunk_summaries: List[Dict[str, Any]], 
        processing_time: float
    ) -> Dict[str, Any]:
        """Create metadata for the summary.
        
        Args:
            chunk_summaries: List of chunk summaries
            processing_time: Processing time in seconds
            
        Returns:
            Summary metadata
        """
        # Count channels and messages
        channels = set()
        total_messages = 0
        
        for chunk in chunk_summaries:
            channel_summary = chunk.get("channel_summary", {})
            channel_list = channel_summary.get("channels", [])
            channels.update(channel_list)
            total_messages += chunk.get("message_count", 0)
        
        return {
            "channel_count": len(channels),
            "total_messages": total_messages,
            "processing_time": round(processing_time, 2),
            "chunk_count": len(chunk_summaries),
            "channels": sorted(list(channels)),
        }

    def create_summary_metadata_from_threads(
        self, 
        thread_summaries: List[Dict[str, Any]], 
        processing_time: float,
        total_messages: int
    ) -> Dict[str, Any]:
        """Create metadata for the summary from thread summaries.
        
        Args:
            thread_summaries: List of thread summaries
            processing_time: Processing time in seconds
            total_messages: Total message count
            
        Returns:
            Summary metadata
        """
        # Get thread IDs and types
        thread_ids = []
        channel_ids = set()
        
        for thread in thread_summaries:
            thread_info = thread.get("thread_info", {})
            thread_ids.append(thread_info.get('id', 0))
            channel_ids.add(thread.get("channel_id", 0))
        
        return {
            "thread_count": len(thread_summaries),
            "total_messages": total_messages,
            "processing_time": round(processing_time, 2),
            "thread_summaries_count": len(thread_summaries),
            "threads": thread_ids,
            "channels": list(channel_ids),
        }

    def create_summary_metadata_from_channels(
        self, 
        channel_summaries: List[Dict[str, Any]], 
        processing_time: float,
        total_messages: int
    ) -> Dict[str, Any]:
        """Create metadata for the summary from channel summaries.
        
        Args:
            channel_summaries: List of channel summaries
            processing_time: Processing time in seconds
            total_messages: Total message count
            
        Returns:
            Summary metadata
        """
        # Get channel IDs
        channel_ids = [channel.get("channel_id", 0) for channel in channel_summaries]
        
        return {
            "channel_count": len(channel_summaries),
            "total_messages": total_messages,
            "processing_time": round(processing_time, 2),
            "channel_summaries_count": len(channel_summaries),
            "channels": channel_ids,
        }

    def format_discord_message(self, summary: str) -> List[str]:
        """Format summary for Discord posting (handle length limits).
        
        Args:
            summary: Full summary text
            
        Returns:
            List of message chunks for Discord
        """
        # Discord message limit is 2000 characters
        max_length = 1900  # Leave some buffer
        chunks = []
        
        # Split by sections first
        sections = self._split_by_sections(summary)
        
        current_chunk = ""
        for section in sections:
            # If adding this section would exceed the limit, start a new chunk
            if len(current_chunk) + len(section) > max_length and current_chunk:
                chunks.append(current_chunk.strip())
                current_chunk = section
            else:
                current_chunk += section
        
        # Add the last chunk
        if current_chunk.strip():
            chunks.append(current_chunk.strip())
        
        # If any chunk is still too long, split it further
        final_chunks = []
        for chunk in chunks:
            if len(chunk) <= max_length:
                final_chunks.append(chunk)
            else:
                # Split by paragraphs
                paragraphs = chunk.split("\n\n")
                current_para = ""
                for para in paragraphs:
                    if len(current_para) + len(para) > max_length and current_para:
                        final_chunks.append(current_para.strip())
                        current_para = para
                    else:
                        current_para += "\n\n" + para if current_para else para
                
                if current_para.strip():
                    final_chunks.append(current_para.strip())
        
        logger.info("Summary formatted for Discord", chunk_count=len(final_chunks))
        return final_chunks

    def _split_by_sections(self, text: str) -> List[str]:
        """Split text by markdown sections.
        
        Args:
            text: Text to split
            
        Returns:
            List of section strings
        """
        # Split by markdown headers
        sections = re.split(r"\n(?=#+ )", text)
        return [section.strip() for section in sections if section.strip()]
