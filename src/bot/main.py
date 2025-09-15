"""Main Discord bot module for NCSA-DR Daily Recap."""

import asyncio
import sys
from typing import Optional

import discord
from discord.ext import commands
from discord import app_commands

from src.schedule.daily import DailyScheduler
from src.utils.config import Config
from src.utils.logging import get_logger, setup_logging
from src.utils.server import run_health_server

# Set up logging
setup_logging()
logger = get_logger(__name__)

# Bot configuration
intents = discord.Intents.default()
intents.message_content = True
intents.guilds = True
intents.messages = True

bot = commands.Bot(
    command_prefix="!",
    intents=intents,
    help_command=None,
)

# Global scheduler instance
scheduler: Optional[DailyScheduler] = None


@bot.event
async def on_ready() -> None:
    """Event handler for when the bot is ready."""
    global scheduler
    
    logger.info(
        "Bot is ready",
        bot_name=bot.user.name if bot.user else "Unknown",
        bot_id=bot.user.id if bot.user else 0,
        guild_count=len(bot.guilds),
    )
    
    # Start the daily scheduler
    if scheduler is None:
        scheduler = DailyScheduler(bot)
        scheduler.start_scheduler()
        logger.info("Daily scheduler started")
    
    # Start health check server in background
    try:
        import asyncio
        asyncio.create_task(run_health_server(Config.HEALTH_CHECK_PORT))
        logger.info("Health check server started", port=Config.HEALTH_CHECK_PORT)
    except Exception as e:
        logger.warning("Failed to start health check server", error=str(e))
    
    # Sync application commands
    try:
        synced = await bot.tree.sync()
        logger.info(f"Synced {len(synced)} application command(s)")
    except Exception as e:
        logger.error("Failed to sync application commands", error=str(e))


@bot.event
async def on_command_error(ctx: commands.Context, error: commands.CommandError) -> None:
    """Event handler for command errors."""
    logger.error("Command error occurred", error=str(error), command=ctx.command)
    
    if isinstance(error, commands.CommandNotFound):
        return
    
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(f"❌ 缺少必要參數: {error.param.name}")
    elif isinstance(error, commands.BadArgument):
        await ctx.send("❌ 參數格式錯誤")
    elif isinstance(error, commands.CommandOnCooldown):
        await ctx.send(f"❌ 指令冷卻中，請等待 {error.retry_after:.1f} 秒")
    else:
        await ctx.send("❌ 執行指令時發生錯誤")


# Application Commands (Slash Commands)

@bot.tree.command(name="ping", description="測試機器人回應速度")
async def ping(interaction: discord.Interaction) -> None:
    """Ping command to test bot responsiveness."""
    latency = round(bot.latency * 1000, 2)
    await interaction.response.send_message(f"🏓 Pong! 延遲: {latency}ms")


@bot.tree.command(name="recap", description="生成每日總結")
@app_commands.describe(
    date="選擇日期：today（今日）或 YYYY-MM-DD 格式的特定日期",
    action="選擇動作"
)
@app_commands.choices(action=[
    app_commands.Choice(name="生成總結", value="generate"),
    app_commands.Choice(name="查看設定", value="config"),
])
async def recap(
    interaction: discord.Interaction, 
    action: app_commands.Choice[str],
    date: Optional[str] = None
) -> None:
    """Recap command for generating daily summaries.
    
    Args:
        action: Action to perform (generate or config)
        date: Date argument (today or YYYY-MM-DD format)
    """
    if action.value == "config":
        # Show current configuration
        config_info = f"""
**目前設定:**
- 伺服器 ID: {Config.DISCORD_GUILD_ID}
- 總結頻道: {Config.DISCORD_SUMMARY_CHANNEL_ID}
- 允許頻道: {Config.CHANNEL_ALLOWLIST or '全部頻道'}
- 拒絕頻道: {Config.CHANNEL_DENYLIST or '無'}
- Gemini 模型: {Config.GEMINI_MODEL}
- 總結時間: {Config.SUMMARY_TIME} ({Config.TZ})
- 保留天數: {Config.STORE_RETENTION_DAYS} 天
        """
        await interaction.response.send_message(config_info)
        return
    
    if action.value == "generate":
        if not date:
            await interaction.response.send_message(
                "❌ 請指定日期參數：`today` 或 `YYYY-MM-DD` 格式", 
                ephemeral=True
            )
            return
        
        await interaction.response.send_message("📝 正在生成總結...")
        
        try:
            from datetime import datetime, timezone
            
            if date.lower() == "today":
                target_date = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
            else:
                # Try to parse date
                target_date = datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            
            await scheduler.run_summary_for_date(target_date)
            await interaction.followup.send("✅ 總結生成完成！")
            
        except ValueError:
            await interaction.followup.send("❌ 日期格式錯誤，請使用 `today` 或 `YYYY-MM-DD` 格式")
        except Exception as e:
            logger.error("Failed to generate summary", date=date, error=str(e))
            await interaction.followup.send(f"❌ 生成總結時發生錯誤: {str(e)}")


# Legacy command support (for backward compatibility)
@bot.command(name="ping")
async def ping_legacy(ctx: commands.Context) -> None:
    """Legacy ping command."""
    latency = round(bot.latency * 1000, 2)
    await ctx.send(f"🏓 Pong! 延遲: {latency}ms (請使用 `/ping` 指令)")


@bot.command(name="recap")
async def recap_legacy(ctx: commands.Context, date_arg: Optional[str] = None) -> None:
    """Legacy recap command."""
    await ctx.send("❌ 此指令已過時，請使用 `/recap` 斜線指令")


async def main() -> None:
    """Main function to run the bot."""
    try:
        # Validate configuration
        Config.validate()
        logger.info("Configuration validated successfully")
        
        # Start the bot
        logger.info("Starting Discord bot...")
        await bot.start(Config.DISCORD_BOT_TOKEN)
        
    except ValueError as e:
        logger.error("Configuration validation failed", error=str(e))
        sys.exit(1)
    except Exception as e:
        logger.error("Failed to start bot", error=str(e))
        sys.exit(1)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
    except Exception as e:
        logger.error("Unexpected error", error=str(e))
        sys.exit(1)
