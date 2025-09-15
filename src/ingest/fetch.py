"""Message fetching and processing for Discord channels."""

import asyncio
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import discord
from discord.ext import commands

from src.utils.config import Config
from src.utils.logging import get_logger

logger = get_logger(__name__)


class MessageFetcher:
    """Handles fetching and processing Discord messages."""

    def __init__(self, bot: commands.Bot) -> None:
        """Initialize the message fetcher.
        
        Args:
            bot: Discord bot instance
        """
        self.bot = bot
        self.config = Config()

    async def fetch_messages_for_date(
        self, 
        target_date: datetime,
        output_dir: Optional[Path] = None
    ) -> Path:
        """Fetch messages for a specific date.
        
        Args:
            target_date: Target date for message fetching
            output_dir: Output directory for messages.jsonl file
            
        Returns:
            Path to the created messages.jsonl file
        """
        if output_dir is None:
            output_dir = Path("data/daily") / target_date.strftime("%Y-%m-%d")
        
        output_dir.mkdir(parents=True, exist_ok=True)
        messages_file = output_dir / "messages.jsonl"
        
        logger.info("Starting message fetch", target_date=target_date.isoformat())
        
        # Get guild
        guild = self.bot.get_guild(self.config.DISCORD_GUILD_ID)
        if not guild:
            raise ValueError(f"Guild {self.config.DISCORD_GUILD_ID} not found")
        
        # Get channels to monitor
        channels = await self._get_monitored_channels(guild)
        logger.info("Found channels to monitor", channel_count=len(channels))
        
        # Fetch messages from all channels
        all_messages = []
        for channel in channels:
            try:
                messages = await self._fetch_channel_messages(channel, target_date)
                all_messages.extend(messages)
                logger.info(
                    "Fetched messages from channel",
                    channel_name=channel.name,
                    message_count=len(messages)
                )
            except Exception as e:
                logger.error(
                    "Failed to fetch messages from channel",
                    channel_name=channel.name,
                    error=str(e)
                )
        
        # Sort messages by timestamp
        all_messages.sort(key=lambda x: x["timestamp"])
        
        # Save messages to JSONL file
        messages_file = self._save_messages_to_file(all_messages, target_date)
        
        logger.info(
            "Message fetch completed",
            total_messages=len(all_messages),
            output_file=str(messages_file)
        )
        
        return messages_file

    async def fetch_messages_for_date_and_channel(
        self, 
        target_date: datetime, 
        channel_id: int
    ) -> Path:
        """Fetch messages for a specific date and channel.
        
        Args:
            target_date: Target date for message fetching
            channel_id: Specific channel ID to fetch from
            
        Returns:
            Path to the saved messages file
        """
        logger.info("Starting message fetch for specific channel", 
                   target_date=target_date.isoformat(), 
                   channel_id=channel_id)
        
        # Get guild
        guild = self.bot.get_guild(self.config.DISCORD_GUILD_ID)
        if not guild:
            raise ValueError(f"Guild {self.config.DISCORD_GUILD_ID} not found")
        
        # Get specific channel
        channel = guild.get_channel(channel_id)
        if not channel:
            raise ValueError(f"Channel {channel_id} not found")
        
        # Check if channel should be monitored
        if not self._should_monitor_channel(channel):
            logger.warning("Channel not in allowlist or in denylist", 
                          channel_id=channel_id, 
                          channel_name=channel.name)
            # Return empty file
            return self._save_messages_to_file([], target_date, channel_id)
        
        # Fetch messages from the specific channel
        try:
            messages = await self._fetch_channel_messages(channel, target_date)
            logger.info(
                "Fetched messages from channel",
                channel_name=channel.name,
                message_count=len(messages)
            )
        except Exception as e:
            logger.error(
                "Failed to fetch messages from channel",
                channel_name=channel.name,
                error=str(e)
            )
            messages = []
        
        # Save messages to file
        output_file = self._save_messages_to_file(messages, target_date, channel_id)
        
        logger.info("Message fetch completed for channel", 
                   channel_id=channel_id,
                   total_messages=len(messages),
                   output_file=str(output_file))
        
        return output_file

    async def fetch_messages_by_threads(
        self, 
        target_date: datetime, 
        channel_id: int
    ) -> Dict[Dict[str, Any], List[Dict[str, Any]]]:
        """Fetch messages grouped by threads for a specific channel.
        
        Args:
            target_date: Target date for message fetching
            channel_id: Specific channel ID to fetch from
            
        Returns:
            Dictionary mapping thread info to list of messages
        """
        logger.info("Starting thread-based message fetch", 
                   target_date=target_date.isoformat(), 
                   channel_id=channel_id)
        
        # Get guild
        guild = self.bot.get_guild(self.config.DISCORD_GUILD_ID)
        if not guild:
            raise ValueError(f"Guild {self.config.DISCORD_GUILD_ID} not found")
        
        # Get specific channel
        channel = guild.get_channel(channel_id)
        if not channel:
            raise ValueError(f"Channel {channel_id} not found")
        
        # Check if channel should be monitored
        if not self._should_monitor_channel(channel):
            logger.warning("Channel not in allowlist or in denylist", 
                          channel_id=channel_id, 
                          channel_name=channel.name)
            return {}
        
        thread_groups = {}
        
        try:
            if hasattr(channel, 'threads'):  # Text channel with threads
                # Main channel messages
                main_messages = await self._fetch_channel_messages(channel, target_date)
                if main_messages:
                    thread_info = {
                        'name': channel.name,
                        'id': channel.id,
                        'type': 'main_channel'
                    }
                    thread_groups[('main', channel.id)] = (thread_info, main_messages)
                
                # Thread messages
                for thread in channel.threads:
                    try:
                        thread_messages = await self._fetch_channel_messages(thread, target_date)
                        if thread_messages:
                            thread_info = {
                                'name': thread.name,
                                'id': thread.id,
                                'type': 'thread',
                                'parent_id': channel.id
                            }
                            thread_groups[('thread', thread.id)] = (thread_info, thread_messages)
                    except Exception as e:
                        logger.error("Failed to fetch thread messages", 
                                   thread_name=thread.name, 
                                   error=str(e))
                        continue
                        
            elif hasattr(channel, 'threads'):  # Forum channel
                # Forum threads
                for thread in channel.threads:
                    try:
                        thread_messages = await self._fetch_channel_messages(thread, target_date)
                        if thread_messages:
                            thread_info = {
                                'name': thread.name,
                                'id': thread.id,
                                'type': 'forum_thread',
                                'parent_id': channel.id
                            }
                            thread_groups[('forum_thread', thread.id)] = (thread_info, thread_messages)
                    except Exception as e:
                        logger.error("Failed to fetch forum thread messages", 
                                   thread_name=thread.name, 
                                   error=str(e))
                        continue
            else:
                # Regular channel without threads
                messages = await self._fetch_channel_messages(channel, target_date)
                if messages:
                    thread_info = {
                        'name': channel.name,
                        'id': channel.id,
                        'type': 'main_channel'
                    }
                    thread_groups[('main', channel.id)] = (thread_info, messages)
            
            logger.info("Thread-based message fetch completed", 
                       channel_id=channel_id,
                       thread_count=len(thread_groups))
            
        except Exception as e:
            logger.error("Failed to fetch messages by threads", 
                        channel_id=channel_id, 
                        error=str(e))
            return {}
        
        return thread_groups

    async def _get_monitored_channels(self, guild: discord.Guild) -> List[discord.abc.GuildChannel]:
        """Get list of channels to monitor based on configuration.
        
        Args:
            guild: Discord guild to get channels from
            
        Returns:
            List of channels to monitor (text channels, forum channels, etc.)
        """
        channels = []
        
        # Get all text channels
        for channel in guild.text_channels:
            if self._should_monitor_channel(channel):
                channels.append(channel)
        
        # Get all forum channels (Discord 論壇頻道)
        for channel in guild.forums:
            if self._should_monitor_channel(channel):
                channels.append(channel)
        
        # Get all stage channels (if they have text)
        for channel in guild.stage_channels:
            if self._should_monitor_channel(channel):
                channels.append(channel)
        
        logger.info("Found channels to monitor", 
                   text_channels=len([c for c in channels if isinstance(c, discord.TextChannel)]),
                   forum_channels=len([c for c in channels if isinstance(c, discord.ForumChannel)]),
                   stage_channels=len([c for c in channels if isinstance(c, discord.StageChannel)]))
        
        return channels
    
    def _should_monitor_channel(self, channel: discord.abc.GuildChannel) -> bool:
        """Check if a channel should be monitored.
        
        Args:
            channel: Discord channel to check
            
        Returns:
            True if channel should be monitored
        """
        # Check if channel is in denylist (ID takes priority over name)
        denylist_ids = self.config.get_channel_denylist_ids()
        if denylist_ids and channel.id in denylist_ids:
            return False
        
        denylist_names = self.config.get_channel_denylist()
        if denylist_names and channel.name in denylist_names:
            return False
        
        # Check allowlist (if specified) - ID takes priority over name
        allowlist_ids = self.config.get_channel_allowlist_ids()
        if allowlist_ids:
            return channel.id in allowlist_ids
        
        allowlist_names = self.config.get_channel_allowlist()
        if allowlist_names:
            return channel.name in allowlist_names
        
        # If no allowlist specified, monitor all channels (except denylist)
        # Only monitor channels that support text messages
        if not hasattr(channel, 'history'):
            return False
        
        return True

    async def _fetch_channel_messages(
        self, 
        channel: discord.abc.GuildChannel, 
        target_date: datetime
    ) -> List[Dict[str, Any]]:
        """Fetch messages from a specific channel for a target date.
        
        Args:
            channel: Discord channel to fetch from
            target_date: Target date for messages
            
        Returns:
            List of processed message dictionaries
        """
        messages = []
        
        # Calculate date range with timezone consideration
        # Use the configured timezone for date calculation
        import pytz
        try:
            tz = pytz.timezone(self.config.TZ)
        except:
            tz = timezone.utc
        
        # Handle timezone-aware datetime
        if target_date.tzinfo is not None:
            # Convert to naive datetime first
            target_date_naive = target_date.replace(tzinfo=None)
        else:
            target_date_naive = target_date
        
        # Create date range in the configured timezone
        start_of_day = tz.localize(target_date_naive.replace(hour=0, minute=0, second=0, microsecond=0))
        end_of_day = tz.localize(target_date_naive.replace(hour=23, minute=59, second=59, microsecond=999999))
        
        # Convert to UTC for Discord API
        start_utc = start_of_day.astimezone(timezone.utc)
        end_utc = end_of_day.astimezone(timezone.utc)
        
        # Add some overlap to catch messages that might be in different timezones
        # Extend range by 2 hours before and after to handle timezone overlaps
        overlap_hours = 2
        start_utc = start_utc - timedelta(hours=overlap_hours)
        end_utc = end_utc + timedelta(hours=overlap_hours)
        
        logger.debug(
            "Fetching messages from channel",
            channel_name=channel.name,
            start_time=start_utc.isoformat(),
            end_time=end_utc.isoformat()
        )
        
        # Fetch messages based on channel type
        if isinstance(channel, discord.ForumChannel):
            # For forum channels, fetch posts and their messages
            messages.extend(await self._fetch_forum_messages(channel, start_utc, end_utc))
        else:
            # For regular text channels (including threads)
            messages.extend(await self._fetch_text_channel_messages(channel, start_utc, end_utc))
        
        return messages

    async def _fetch_text_channel_messages(
        self, 
        channel: discord.abc.GuildChannel, 
        start_utc: datetime, 
        end_utc: datetime
    ) -> List[Dict[str, Any]]:
        """Fetch messages from a text channel and its threads.
        
        Args:
            channel: Text channel to fetch from
            start_utc: Start time in UTC
            end_utc: End time in UTC
            
        Returns:
            List of processed message dictionaries
        """
        messages = []
        
        try:
            # Fetch messages from the main channel
            async for message in channel.history(
                after=start_utc,
                before=end_utc,
                limit=None
            ):
                if message.author.bot or message.author.name in self.config.USER_DENYLIST:
                    continue
                
                processed_message = await self._process_message(message)
                if processed_message:
                    messages.append(processed_message)
            
            # Fetch messages from threads if this is a text channel
            if isinstance(channel, discord.TextChannel):
                # Get archived threads
                async for thread in channel.archived_threads(limit=None):
                    if start_utc <= thread.created_at <= end_utc:
                        # Process the thread's initial message
                        if thread.starter_message:
                            processed_message = await self._process_message(thread.starter_message)
                            if processed_message:
                                processed_message["is_thread_starter"] = True
                                processed_message["thread_name"] = thread.name
                                messages.append(processed_message)
                        
                        # Fetch messages from the thread
                        async for message in thread.history(
                            after=start_utc,
                            before=end_utc,
                            limit=None
                        ):
                            if message.author.bot or message.author.name in self.config.USER_DENYLIST:
                                continue
                            
                            processed_message = await self._process_message(message)
                            if processed_message:
                                processed_message["is_thread_message"] = True
                                processed_message["thread_name"] = thread.name
                                messages.append(processed_message)
                
                # Get active threads
                for thread in channel.threads:
                    if start_utc <= thread.created_at <= end_utc:
                        # Process the thread's initial message
                        if thread.starter_message:
                            processed_message = await self._process_message(thread.starter_message)
                            if processed_message:
                                processed_message["is_thread_starter"] = True
                                processed_message["thread_name"] = thread.name
                                messages.append(processed_message)
                        
                        # Fetch messages from the thread
                        async for message in thread.history(
                            after=start_utc,
                            before=end_utc,
                            limit=None
                        ):
                            if message.author.bot or message.author.name in self.config.USER_DENYLIST:
                                continue
                            
                            processed_message = await self._process_message(message)
                            if processed_message:
                                processed_message["is_thread_message"] = True
                                processed_message["thread_name"] = thread.name
                                messages.append(processed_message)
                                
        except Exception as e:
            logger.error("Failed to fetch text channel messages", 
                        channel_name=channel.name, 
                        error=str(e))
        
        return messages

    async def _fetch_forum_messages(
        self, 
        forum_channel: discord.ForumChannel, 
        start_utc: datetime, 
        end_utc: datetime
    ) -> List[Dict[str, Any]]:
        """Fetch messages from a forum channel (posts and their threads).
        
        Args:
            forum_channel: Forum channel to fetch from
            start_utc: Start time in UTC
            end_utc: End time in UTC
            
        Returns:
            List of processed message dictionaries
        """
        messages = []
        
        try:
            # Get all threads in the forum
            async for thread in forum_channel.archived_threads(limit=None):
                # Process the thread's initial message (post) if it's in time range
                if thread.starter_message and start_utc <= thread.starter_message.created_at <= end_utc:
                    processed_message = await self._process_message(thread.starter_message)
                    if processed_message:
                        # Mark as forum post
                        processed_message["is_forum_post"] = True
                        processed_message["forum_channel"] = forum_channel.name
                        messages.append(processed_message)
                
                # Fetch messages from the thread (regardless of thread creation time)
                async for message in thread.history(
                    after=start_utc,
                    before=end_utc,
                    limit=None
                ):
                    if message.author.bot or message.author.name in self.config.USER_DENYLIST:
                        continue
                    
                    processed_message = await self._process_message(message)
                    if processed_message:
                        # Mark as forum thread message
                        processed_message["is_forum_thread"] = True
                        processed_message["forum_channel"] = forum_channel.name
                        processed_message["thread_name"] = thread.name
                        messages.append(processed_message)
            
            # Also check active threads
            for thread in forum_channel.threads:
                # Process the thread's initial message (post) if it's in time range
                if thread.starter_message and start_utc <= thread.starter_message.created_at <= end_utc:
                    processed_message = await self._process_message(thread.starter_message)
                    if processed_message:
                        processed_message["is_forum_post"] = True
                        processed_message["forum_channel"] = forum_channel.name
                        messages.append(processed_message)
                
                # Fetch messages from the thread (regardless of thread creation time)
                async for message in thread.history(
                    after=start_utc,
                    before=end_utc,
                    limit=None
                ):
                    if message.author.bot or message.author.name in self.config.USER_DENYLIST:
                        continue
                    
                    processed_message = await self._process_message(message)
                    if processed_message:
                        processed_message["is_forum_thread"] = True
                        processed_message["forum_channel"] = forum_channel.name
                        processed_message["thread_name"] = thread.name
                        messages.append(processed_message)
                            
        except Exception as e:
            logger.error("Failed to fetch forum messages", 
                        forum_channel=forum_channel.name, 
                        error=str(e))
        
        return messages

    async def _process_message(self, message: discord.Message) -> Optional[Dict[str, Any]]:
        """Process a Discord message into a standardized format.
        
        Args:
            message: Discord message to process
            
        Returns:
            Processed message dictionary or None if should be skipped
        """
        # Skip empty messages
        if not message.content and not message.attachments and not message.embeds:
            return None
        
        # Process content
        content = message.content or ""
        
        # Process attachments
        attachments = []
        for attachment in message.attachments:
            attachments.append({
                "filename": attachment.filename,
                "url": attachment.url,
                "size": attachment.size,
                "content_type": attachment.content_type,
            })
        
        # Process embeds
        embeds = []
        for embed in message.embeds:
            embeds.append({
                "title": embed.title,
                "description": embed.description,
                "url": embed.url,
                "color": embed.color.value if embed.color else None,
                "fields": [
                    {
                        "name": field.name,
                        "value": field.value,
                        "inline": field.inline,
                    }
                    for field in embed.fields
                ],
            })
        
        # Process mentions
        mentions = [user.name for user in message.mentions]
        
        # Process role mentions
        role_mentions = [role.name for role in message.role_mentions]
        
        # Process channel mentions
        channel_mentions = [channel.name for channel in message.channel_mentions]
        
        # Process reactions
        reactions = []
        for reaction in message.reactions:
            reactions.append({
                "emoji": str(reaction.emoji),
                "count": reaction.count,
            })
        
        # Process thread information if message is in a thread
        thread_info = None
        if isinstance(message.channel, discord.Thread):
            thread_info = {
                "name": message.channel.name,
                "id": message.channel.id,
                "parent_channel": message.channel.parent.name if message.channel.parent else None,
            }
        
        # Generate channel link for Discord
        channel_link = f"<#{message.channel.id}>"
        
        return {
            "id": message.id,
            "channel": message.channel.name,
            "channel_id": message.channel.id,
            "channel_link": channel_link,
            "thread": thread_info,
            "author": {
                "id": message.author.id,
                "name": message.author.name,
                "display_name": message.author.display_name,
                "bot": message.author.bot,
            },
            "content": content,
            "timestamp": message.created_at.isoformat(),
            "edited_timestamp": message.edited_at.isoformat() if message.edited_at else None,
            "attachments": attachments,
            "embeds": embeds,
            "mentions": mentions,
            "role_mentions": role_mentions,
            "channel_mentions": channel_mentions,
            "reactions": reactions,
            "pinned": message.pinned,
            "reference": {
                "message_id": message.reference.message_id if message.reference else None,
                "channel_id": message.reference.channel_id if message.reference else None,
            } if message.reference else None,
        }

    async def _save_messages_to_file(
        self, 
        messages: List[Dict[str, Any]], 
        output_file: Path
    ) -> None:
        """Save messages to a JSONL file.
        
        Args:
            messages: List of message dictionaries
            output_file: Output file path
        """
        with open(output_file, "w", encoding="utf-8") as f:
            for message in messages:
                json.dump(message, f, ensure_ascii=False)
                f.write("\n")
        
        logger.info("Messages saved to file", file_path=str(output_file), count=len(messages))

    def _save_messages_to_file(
        self, 
        messages: List[Dict[str, Any]], 
        target_date: datetime,
        channel_id: int = None
    ) -> Path:
        """Save messages to a JSONL file with optional channel ID.
        
        Args:
            messages: List of message dictionaries
            target_date: Target date for file naming
            channel_id: Optional channel ID for file naming
            
        Returns:
            Path to the saved file
        """
        # Create output directory
        output_dir = Path("data/daily") / target_date.strftime("%Y-%m-%d")
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Create filename
        if channel_id:
            filename = f"messages_channel_{channel_id}.jsonl"
        else:
            filename = "messages.jsonl"
        
        output_file = output_dir / filename
        
        with open(output_file, "w", encoding="utf-8") as f:
            for message in messages:
                json.dump(message, f, ensure_ascii=False)
                f.write("\n")
        
        logger.info("Messages saved to file", file_path=str(output_file), count=len(messages))
        return output_file
