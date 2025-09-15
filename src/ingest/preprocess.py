"""Message preprocessing and chunking for LLM processing."""

import hashlib
import re
from typing import Any, Dict, List, Set, Tuple

import tiktoken

from src.utils.config import Config
from src.utils.logging import get_logger

logger = get_logger(__name__)


class MessagePreprocessor:
    """Handles message preprocessing and chunking for LLM processing."""

    def __init__(self) -> None:
        """Initialize the message preprocessor."""
        self.config = Config()
        self.encoding = tiktoken.get_encoding("cl100k_base")  # GPT-4 encoding
        
        # Compile regex patterns for efficiency
        self.mention_pattern = re.compile(r"<@!?(\d+)>")
        self.role_mention_pattern = re.compile(r"<@&(\d+)>")
        self.channel_mention_pattern = re.compile(r"<#(\d+)>")
        self.url_pattern = re.compile(r"https?://[^\s]+")
        self.emoji_pattern = re.compile(r"<a?:\w+:\d+>")

    def preprocess_messages(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Preprocess messages for LLM processing.
        
        Args:
            messages: Raw message data from Discord
            
        Returns:
            Preprocessed messages ready for LLM processing
        """
        logger.info("Starting message preprocessing", message_count=len(messages))
        
        # Step 1: Deduplicate messages
        deduplicated = self._deduplicate_messages(messages)
        logger.info("Deduplication completed", 
                   original_count=len(messages), 
                   deduplicated_count=len(deduplicated))
        
        # Step 2: Normalize and clean messages
        normalized = self._normalize_messages(deduplicated)
        logger.info("Normalization completed")
        
        # Step 3: Simplify attachments and references
        simplified = self._simplify_attachments_and_references(normalized)
        logger.info("Simplification completed")
        
        # Step 4: Normalize mentions
        mention_normalized = self._normalize_mentions(simplified)
        logger.info("Mention normalization completed")
        
        logger.info("Message preprocessing completed", 
                   final_count=len(mention_normalized))
        
        return mention_normalized

    def chunk_messages(
        self, 
        messages: List[Dict[str, Any]], 
        max_tokens_per_chunk: int = 4000
    ) -> List[Dict[str, Any]]:
        """Chunk messages into smaller pieces for LLM processing.
        
        Args:
            messages: Preprocessed messages
            max_tokens_per_chunk: Maximum tokens per chunk
            
        Returns:
            List of message chunks
        """
        logger.info("Starting message chunking", 
                   message_count=len(messages), 
                   max_tokens=max_tokens_per_chunk)
        
        chunks = []
        current_chunk = []
        current_tokens = 0
        
        for message in messages:
            message_tokens = self._count_tokens(self._message_to_text(message))
            
            # If adding this message would exceed the limit, start a new chunk
            if current_tokens + message_tokens > max_tokens_per_chunk and current_chunk:
                chunks.append({
                    "chunk_id": len(chunks),
                    "messages": current_chunk,
                    "token_count": current_tokens,
                    "channel_summary": self._get_channel_summary(current_chunk),
                })
                current_chunk = []
                current_tokens = 0
            
            current_chunk.append(message)
            current_tokens += message_tokens
        
        # Add the last chunk if it has messages
        if current_chunk:
            chunks.append({
                "chunk_id": len(chunks),
                "messages": current_chunk,
                "token_count": current_tokens,
                "channel_summary": self._get_channel_summary(current_chunk),
            })
        
        logger.info("Message chunking completed", chunk_count=len(chunks))
        return chunks

    def _deduplicate_messages(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Remove duplicate messages based on content and timestamp.
        
        Args:
            messages: List of message dictionaries
            
        Returns:
            Deduplicated messages
        """
        seen_hashes: Set[str] = set()
        deduplicated = []
        
        for message in messages:
            # Create a hash based on content, author, and timestamp
            content_hash = self._create_message_hash(message)
            
            if content_hash not in seen_hashes:
                seen_hashes.add(content_hash)
                deduplicated.append(message)
        
        return deduplicated

    def _create_message_hash(self, message: Dict[str, Any]) -> str:
        """Create a hash for message deduplication.
        
        Args:
            message: Message dictionary
            
        Returns:
            Hash string
        """
        # Use content, author, and timestamp for deduplication
        content = message.get("content", "")
        author_id = message.get("author", {}).get("id", "")
        timestamp = message.get("timestamp", "")
        
        hash_string = f"{content}|{author_id}|{timestamp}"
        return hashlib.md5(hash_string.encode()).hexdigest()

    def _normalize_messages(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Normalize message content and metadata.
        
        Args:
            messages: List of message dictionaries
            
        Returns:
            Normalized messages
        """
        normalized = []
        
        for message in messages:
            # Normalize content
            content = message.get("content", "")
            if content:
                # Remove excessive whitespace
                content = re.sub(r"\s+", " ", content).strip()
                message["content"] = content
            
            # Normalize author information
            author = message.get("author", {})
            if author:
                # Ensure display_name is set
                if not author.get("display_name"):
                    author["display_name"] = author.get("name", "Unknown")
            
            # Normalize channel information
            if not message.get("channel"):
                message["channel"] = "unknown"
            
            normalized.append(message)
        
        return normalized

    def _simplify_attachments_and_references(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Simplify attachments and references to reduce token usage.
        
        Args:
            messages: List of message dictionaries
            
        Returns:
            Messages with simplified attachments and references
        """
        simplified = []
        
        for message in messages:
            # Simplify attachments
            attachments = message.get("attachments", [])
            if attachments:
                simplified_attachments = []
                for attachment in attachments[:3]:  # Limit to first 3 attachments
                    simplified_attachments.append({
                        "filename": attachment.get("filename", "unknown"),
                        "type": attachment.get("content_type", "unknown"),
                    })
                message["attachments"] = simplified_attachments
            
            # Simplify embeds
            embeds = message.get("embeds", [])
            if embeds:
                simplified_embeds = []
                for embed in embeds[:2]:  # Limit to first 2 embeds
                    title = embed.get("title") or ""
                    description = embed.get("description") or ""
                    simplified_embeds.append({
                        "title": title[:100],  # Truncate title
                        "description": description[:200],  # Truncate description
                    })
                message["embeds"] = simplified_embeds
            
            # Simplify reactions (keep only top 5)
            reactions = message.get("reactions", [])
            if reactions:
                message["reactions"] = sorted(
                    reactions, 
                    key=lambda x: x.get("count", 0), 
                    reverse=True
                )[:5]
            
            simplified.append(message)
        
        return simplified

    def _normalize_mentions(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Normalize mentions in message content.
        
        Args:
            messages: List of message dictionaries
            
        Returns:
            Messages with normalized mentions
        """
        normalized = []
        
        for message in messages:
            content = message.get("content", "")
            if content:
                # Replace user mentions with display name (no @ symbol)
                content = self.mention_pattern.sub(r"\1", content)
                
                # Replace role mentions with @rolename
                content = self.role_mention_pattern.sub(r"@\1", content)
                
                # Replace channel mentions with #channelname
                content = self.channel_mention_pattern.sub(r"#\1", content)
                
                message["content"] = content
            
            normalized.append(message)
        
        return normalized

    def _count_tokens(self, text: str) -> int:
        """Count tokens in text using tiktoken.
        
        Args:
            text: Text to count tokens for
            
        Returns:
            Number of tokens
        """
        return len(self.encoding.encode(text))

    def _message_to_text(self, message: Dict[str, Any]) -> str:
        """Convert message to text for token counting.
        
        Args:
            message: Message dictionary
            
        Returns:
            Text representation of the message
        """
        parts = []
        
        # Add author and timestamp
        author = message.get("author", {})
        author_name = author.get("display_name", author.get("name", "Unknown"))
        timestamp = message.get("timestamp", "")
        parts.append(f"[{timestamp}] {author_name}:")
        
        # Add content
        content = message.get("content", "")
        if content:
            parts.append(content)
        
        # Add attachment info
        attachments = message.get("attachments", [])
        if attachments:
            attachment_names = [att.get("filename", "unknown") for att in attachments]
            parts.append(f"[附件: {', '.join(attachment_names)}]")
        
        # Add embed info
        embeds = message.get("embeds", [])
        if embeds:
            embed_titles = []
            for emb in embeds:
                title = emb.get("title")
                if title:
                    embed_titles.append(title)
            if embed_titles:
                parts.append(f"[嵌入: {', '.join(embed_titles)}]")
        
        return " ".join(parts)

    def _get_channel_summary(self, messages: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Get summary information for a chunk of messages.
        
        Args:
            messages: List of messages in the chunk
            
        Returns:
            Channel summary dictionary
        """
        if not messages:
            return {}
        
        # Get unique channels
        channels = list(set(msg.get("channel", "unknown") for msg in messages))
        
        # Get unique authors
        authors = list(set(
            msg.get("author", {}).get("display_name", "Unknown") 
            for msg in messages
        ))
        
        # Count message types
        total_messages = len(messages)
        messages_with_attachments = sum(1 for msg in messages if msg.get("attachments"))
        messages_with_embeds = sum(1 for msg in messages if msg.get("embeds"))
        
        # Get time range safely
        time_range = {}
        if messages:
            first_msg = messages[0]
            last_msg = messages[-1]
            if first_msg and last_msg:
                time_range = {
                    "start": first_msg.get("timestamp", ""),
                    "end": last_msg.get("timestamp", ""),
                }
        
        return {
            "channels": channels,
            "authors": authors,
            "total_messages": total_messages,
            "messages_with_attachments": messages_with_attachments,
            "messages_with_embeds": messages_with_embeds,
            "time_range": time_range,
        }
