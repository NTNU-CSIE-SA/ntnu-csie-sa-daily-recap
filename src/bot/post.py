"""Message posting utilities for Discord with rate limiting and chunking."""

import asyncio
from typing import List, Optional

import discord
from discord.ext import commands
from tenacity import retry, stop_after_attempt, wait_exponential

from src.utils.config import Config
from src.utils.logging import get_logger

logger = get_logger(__name__)


class MessagePoster:
    """Handles posting messages to Discord with rate limiting and chunking."""

    def __init__(self, bot: commands.Bot) -> None:
        """Initialize the message poster.
        
        Args:
            bot: Discord bot instance
        """
        self.bot = bot
        self.config = Config()
        self.rate_limit_delay = 1.0  # Delay between messages in seconds

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10)
    )
    async def post_summary(
        self, 
        summary: str, 
        channel_id: int,
        title: Optional[str] = None
    ) -> List[discord.Message]:
        """Post a summary to Discord with automatic chunking.
        
        Args:
            summary: Summary text to post
            channel_id: Target channel ID
            title: Optional title for the summary
            
        Returns:
            List of posted messages
        """
        channel = self.bot.get_channel(channel_id)
        if not channel:
            raise ValueError(f"Channel {channel_id} not found")
        
        logger.info("Posting summary to Discord", channel_id=channel_id)
        
        # Split summary into chunks
        chunks = self._split_message(summary)
        
        # Add title to first chunk if provided
        if title and chunks:
            chunks[0] = f"**{title}**\n\n{chunks[0]}"
        
        # Post each chunk
        posted_messages = []
        for i, chunk in enumerate(chunks):
            try:
                message = await self._post_chunk(channel, chunk, i + 1, len(chunks))
                posted_messages.append(message)
                
                # Add delay between messages to avoid rate limiting
                if i < len(chunks) - 1:
                    await asyncio.sleep(self.rate_limit_delay)
                    
            except Exception as e:
                logger.error("Failed to post chunk", chunk_index=i, error=str(e))
                raise
        
        logger.info("Summary posted successfully", 
                   message_count=len(posted_messages),
                   channel_id=channel_id)
        
        return posted_messages

    async def _post_chunk(
        self, 
        channel: discord.TextChannel, 
        chunk: str, 
        chunk_number: int, 
        total_chunks: int
    ) -> discord.Message:
        """Post a single chunk to Discord.
        
        Args:
            channel: Target channel
            chunk: Chunk text to post
            chunk_number: Current chunk number (1-based)
            total_chunks: Total number of chunks
            
        Returns:
            Posted message
        """
        # Add chunk indicator if there are multiple chunks
        if total_chunks > 1:
            chunk_header = f"**頁面 {chunk_number}/{total_chunks}**\n\n"
            chunk = chunk_header + chunk
        
        # Ensure chunk doesn't exceed Discord's limit
        if len(chunk) > 2000:
            chunk = chunk[:1997] + "..."
        
        return await channel.send(chunk)

    def _split_message(self, message: str, max_length: int = 1900) -> List[str]:
        """Split a message into chunks that fit Discord's limits.
        
        Args:
            message: Message to split
            max_length: Maximum length per chunk
            
        Returns:
            List of message chunks
        """
        if len(message) <= max_length:
            return [message]
        
        chunks = []
        current_chunk = ""
        
        # Split by sections first (markdown headers)
        sections = self._split_by_sections(message)
        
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
        
        # If any chunk is still too long, split it further by paragraphs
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
        
        return final_chunks

    def _split_by_sections(self, text: str) -> List[str]:
        """Split text by markdown sections.
        
        Args:
            text: Text to split
            
        Returns:
            List of section strings
        """
        import re
        
        # Split by markdown headers
        sections = re.split(r"\n(?=#+ )", text)
        return [section.strip() for section in sections if section.strip()]

    async def post_error_message(
        self, 
        channel_id: int, 
        error: str, 
        context: Optional[str] = None
    ) -> discord.Message:
        """Post an error message to Discord.
        
        Args:
            channel_id: Target channel ID
            error: Error message
            context: Optional context information
            
        Returns:
            Posted error message
        """
        channel = self.bot.get_channel(channel_id)
        if not channel:
            raise ValueError(f"Channel {channel_id} not found")
        
        error_text = f"❌ **錯誤**: {error}"
        if context:
            error_text += f"\n\n**上下文**: {context}"
        
        return await channel.send(error_text)

    async def post_success_message(
        self, 
        channel_id: int, 
        message: str
    ) -> discord.Message:
        """Post a success message to Discord.
        
        Args:
            channel_id: Target channel ID
            message: Success message
            
        Returns:
            Posted success message
        """
        channel = self.bot.get_channel(channel_id)
        if not channel:
            raise ValueError(f"Channel {channel_id} not found")
        
        success_text = f"✅ {message}"
        return await channel.send(success_text)

    async def post_status_message(
        self, 
        channel_id: int, 
        status: str, 
        details: Optional[str] = None
    ) -> discord.Message:
        """Post a status message to Discord.
        
        Args:
            channel_id: Target channel ID
            status: Status message
            details: Optional details
            
        Returns:
            Posted status message
        """
        channel = self.bot.get_channel(channel_id)
        if not channel:
            raise ValueError(f"Channel {channel_id} not found")
        
        status_text = f"📊 **狀態**: {status}"
        if details:
            status_text += f"\n\n{details}"
        
        return await channel.send(status_text)

    def set_rate_limit_delay(self, delay: float) -> None:
        """Set the delay between messages to avoid rate limiting.
        
        Args:
            delay: Delay in seconds
        """
        self.rate_limit_delay = delay
        logger.info("Rate limit delay updated", delay=delay)
