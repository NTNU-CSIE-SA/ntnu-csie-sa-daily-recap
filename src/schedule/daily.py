"""Daily scheduling for message collection and summarization."""

import asyncio
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

# Import bot will be done at runtime to avoid circular import
from src.ingest.fetch import MessageFetcher
from src.ingest.preprocess import MessagePreprocessor
from src.llm.gemini import GeminiSummarizer
from src.utils.config import Config
from src.utils.format import SummaryFormatter
from src.utils.logging import get_logger

logger = get_logger(__name__)


class DailyScheduler:
    """Handles daily scheduling of message collection and summarization."""

    def __init__(self, bot=None) -> None:
        """Initialize the daily scheduler.
        
        Args:
            bot: Discord bot instance (will be set later if None)
        """
        self.config = Config()
        self.scheduler = AsyncIOScheduler(timezone=self.config.TZ)
        self.bot = bot
        self.fetcher = None  # Will be initialized when bot is set
        self.preprocessor = MessagePreprocessor()
        self.summarizer = GeminiSummarizer()
        self.formatter = SummaryFormatter()

    def start_scheduler(self) -> None:
        """Start the daily scheduler."""
        # Schedule daily summary at configured time
        summary_time = self.config.SUMMARY_TIME.split(":")
        hour = int(summary_time[0])
        minute = int(summary_time[1])
        
        self.scheduler.add_job(
            self._daily_summary_job,
            CronTrigger(hour=hour, minute=minute, timezone=self.config.TZ),
            id="daily_summary",
            name="Daily Summary Generation",
            replace_existing=True,
        )
        
        self.scheduler.start()
        logger.info(
            "Daily scheduler started",
            summary_time=self.config.SUMMARY_TIME,
            timezone=self.config.TZ
        )

    def stop_scheduler(self) -> None:
        """Stop the daily scheduler."""
        self.scheduler.shutdown()
        logger.info("Daily scheduler stopped")

    async def _daily_summary_job(self) -> None:
        """Daily summary generation job."""
        try:
            logger.info("Starting daily summary job")
            
            # Get yesterday's date (since we run at 23:59)
            target_date = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
            
            # Run the complete pipeline
            await self._run_summary_pipeline(target_date)
            
            logger.info("Daily summary job completed successfully")
            
        except Exception as e:
            logger.error("Daily summary job failed", error=str(e))

    async def run_summary_for_date(self, target_date: datetime) -> None:
        """Run summary for a specific date.
        
        Args:
            target_date: Target date for summary generation
        """
        logger.info("Running summary for specific date", date=target_date.isoformat())
        
        try:
            await self._run_summary_pipeline(target_date)
            logger.info("Summary for specific date completed", date=target_date.isoformat())
        except Exception as e:
            logger.error("Summary for specific date failed", 
                        date=target_date.isoformat(), 
                        error=str(e))
            raise

    def _ensure_fetcher(self) -> None:
        """Ensure fetcher is initialized with bot."""
        if self.fetcher is None:
            if self.bot is None:
                raise RuntimeError("Bot instance not set. Call set_bot() first.")
            from src.ingest.fetch import MessageFetcher
            self.fetcher = MessageFetcher(self.bot)

    async def _run_summary_pipeline(self, target_date: datetime) -> None:
        """Run the complete summary pipeline by channel and thread.
        
        Args:
            target_date: Target date for processing
        """
        self._ensure_fetcher()
        start_time = datetime.now()
        
        # Get allowed channels
        allowed_channel_ids = self.config.get_channel_allowlist_ids()
        if not allowed_channel_ids:
            logger.info("No channels in allowlist, skipping summary generation")
            return
        
        # Process each channel and its threads separately
        all_thread_summaries = []
        total_messages = 0
        
        for channel_id in allowed_channel_ids:
            try:
                logger.info("Processing channel", channel_id=channel_id)
                
                # Step 1: Fetch messages grouped by thread for this channel
                thread_groups = await self.fetcher.fetch_messages_by_threads(target_date, channel_id)
                
                if not thread_groups:
                    logger.info("No thread groups found for channel", channel_id=channel_id)
                    continue
                
                # Step 2: Process each thread group
                for thread_key, (thread_info, messages) in thread_groups.items():
                    try:
                        logger.info("Processing thread", 
                                   channel_id=channel_id, 
                                   thread_name=thread_info.get('name', 'main'),
                                   message_count=len(messages))
                        
                        if not messages:
                            continue
                        
                        total_messages += len(messages)
                        
                        # Step 3: Preprocess messages for this thread
                        preprocessed_messages = self.preprocessor.preprocess_messages(messages)
                        
                        if not preprocessed_messages:
                            logger.info("No preprocessed messages for thread", 
                                       thread_name=thread_info.get('name', 'main'))
                            continue
                        
                        # Step 4: Generate thread summary
                        thread_summary = await self.summarizer.summarize_thread(
                            preprocessed_messages, 
                            target_date, 
                            channel_id, 
                            thread_info
                        )
                        
                        # Only add non-empty thread summaries
                        if thread_summary is not None:
                            all_thread_summaries.append(thread_summary)
                        
                        logger.info("Thread processing completed", 
                                   thread_name=thread_info.get('name', 'main'),
                                   message_count=len(preprocessed_messages))
                        
                    except Exception as e:
                        logger.error("Failed to process thread", 
                                   thread_name=thread_info.get('name', 'main'),
                                   error=str(e))
                        continue
                
                logger.info("Channel processing completed", channel_id=channel_id)
                
            except Exception as e:
                logger.error("Failed to process channel", 
                           channel_id=channel_id, 
                           error=str(e))
                continue
        
        # Check if we have any thread summaries
        if not all_thread_summaries:
            logger.info("No thread summaries generated, skipping global summary")
            return
        
        # Step 5: Generate global summary from all threads
        logger.info("Step 5: Generating global summary from all threads")
        global_summary = await self.summarizer.summarize_global_from_threads(all_thread_summaries, target_date)
        
        # Step 6: Format and save summary
        logger.info("Step 6: Formatting and saving summary")
        processing_time = (datetime.now() - start_time).total_seconds()
        metadata = self.formatter.create_summary_metadata_from_threads(all_thread_summaries, processing_time, total_messages)
        
        formatted_summary = self.formatter.format_summary(
            global_summary, 
            target_date, 
            metadata
        )
        
        # Save summary to file
        output_dir = Path("data/daily") / target_date.strftime("%Y-%m-%d")
        summary_file = self.formatter.save_summary(formatted_summary, target_date, output_dir)
        
        # Step 7: Post to Discord (if bot is available)
        if self.bot and self.bot.is_ready():
            logger.info("Step 7: Posting to Discord")
            await self._post_summary_to_discord(formatted_summary, target_date)
        else:
            logger.warning("Bot not ready, skipping Discord posting")
        
        logger.info(
            "Summary pipeline completed",
            date=target_date.isoformat(),
            processing_time=processing_time,
            summary_file=str(summary_file)
        )

    def _load_messages_from_file(self, messages_file: Path) -> list:
        """Load messages from JSONL file.
        
        Args:
            messages_file: Path to messages.jsonl file
            
        Returns:
            List of message dictionaries
        """
        import json
        
        messages = []
        if messages_file.exists():
            with open(messages_file, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        try:
                            message = json.loads(line)
                            messages.append(message)
                        except json.JSONDecodeError as e:
                            logger.warning("Failed to parse message line", error=str(e))
        
        return messages

    async def _post_summary_to_discord(self, summary: str, target_date: datetime) -> None:
        """Post summary to Discord.
        
        Args:
            summary: Formatted summary text
            target_date: Target date
        """
        try:
            # Get summary channel
            channel = self.bot.get_channel(self.config.DISCORD_SUMMARY_CHANNEL_ID)
            if not channel:
                logger.error("Summary channel not found", channel_id=self.config.DISCORD_SUMMARY_CHANNEL_ID)
                return
            
            # Format summary for Discord (handle length limits)
            message_chunks = self.formatter.format_discord_message(summary)
            
            # Post each chunk
            for i, chunk in enumerate(message_chunks):
                if i == 0:
                    # First chunk gets the main message
                    await channel.send(chunk)
                else:
                    # Subsequent chunks are sent as replies
                    await channel.send(f"**續上頁 ({i+1}/{len(message_chunks)})**\n{chunk}")
                
                # Add delay between messages to avoid rate limiting
                if i < len(message_chunks) - 1:
                    await asyncio.sleep(1)
            
            logger.info("Summary posted to Discord", 
                       channel_id=self.config.DISCORD_SUMMARY_CHANNEL_ID,
                       chunk_count=len(message_chunks))
            
        except Exception as e:
            logger.error("Failed to post summary to Discord", error=str(e))

    def get_scheduler_status(self) -> dict:
        """Get current scheduler status.
        
        Returns:
            Scheduler status dictionary
        """
        jobs = self.scheduler.get_jobs()
        return {
            "running": self.scheduler.running,
            "job_count": len(jobs),
            "jobs": [
                {
                    "id": job.id,
                    "name": job.name,
                    "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
                }
                for job in jobs
            ],
        }
