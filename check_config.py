#!/usr/bin/env python3
"""Configuration validation tool for NCSA-DR Daily Recap Bot."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.utils.config import Config
from src.utils.logging import get_logger

logger = get_logger(__name__)


def validate_configuration():
    """Validate the current configuration."""
    print("🔍 檢查 NCSA-DR 機器人配置...")
    print("=" * 50)
    
    try:
        # Validate required configuration
        Config.validate()
        print("✅ 必要配置驗證通過")
    except ValueError as e:
        print(f"❌ 配置驗證失敗: {e}")
        return False
    
    # Check Discord configuration
    print("\n📱 Discord 配置:")
    print(f"  Bot Token: {'✅ 已設定' if Config.DISCORD_BOT_TOKEN else '❌ 未設定'}")
    print(f"  Guild ID: {Config.DISCORD_GUILD_ID if Config.DISCORD_GUILD_ID else '❌ 未設定'}")
    print(f"  Summary Channel ID: {Config.DISCORD_SUMMARY_CHANNEL_ID if Config.DISCORD_SUMMARY_CHANNEL_ID else '❌ 未設定'}")
    
    # Check Gemini configuration
    print("\n🤖 Gemini AI 配置:")
    print(f"  API Key: {'✅ 已設定' if Config.GEMINI_API_KEY else '❌ 未設定'}")
    print(f"  Model: {Config.GEMINI_MODEL}")
    print(f"  Max Tokens: {Config.MAX_TOKENS_PER_SUMMARY}")
    print(f"  Temperature: {Config.TEMPERATURE}")
    
    # Check channel configuration
    print("\n📺 頻道監控配置:")
    
    # Channel allowlist
    allowlist_ids = Config.get_channel_allowlist_ids()
    allowlist_names = Config.get_channel_allowlist()
    
    if allowlist_ids:
        print(f"  允許清單 (ID): {len(allowlist_ids)} 個頻道")
        for channel_id in allowlist_ids:
            print(f"    - {channel_id}")
    elif allowlist_names:
        print(f"  允許清單 (名稱): {len(allowlist_names)} 個頻道")
        for channel_name in allowlist_names:
            print(f"    - {channel_name}")
    else:
        print("  允許清單: 未設定 (將監控所有頻道)")
    
    # Channel denylist
    denylist_ids = Config.get_channel_denylist_ids()
    denylist_names = Config.get_channel_denylist()
    
    if denylist_ids:
        print(f"  拒絕清單 (ID): {len(denylist_ids)} 個頻道")
        for channel_id in denylist_ids:
            print(f"    - {channel_id}")
    
    if denylist_names:
        print(f"  拒絕清單 (名稱): {len(denylist_names)} 個頻道")
        for channel_name in denylist_names:
            print(f"    - {channel_name}")
    
    if not denylist_ids and not denylist_names:
        print("  拒絕清單: 未設定")
    
    # User denylist
    user_denylist = Config.get_user_denylist()
    if user_denylist:
        print(f"  使用者拒絕清單: {len(user_denylist)} 個使用者")
        for user_name in user_denylist:
            print(f"    - {user_name}")
    else:
        print("  使用者拒絕清單: 未設定")
    
    # Schedule configuration
    print("\n⏰ 排程配置:")
    print(f"  時區: {Config.TZ}")
    print(f"  總結時間: {Config.SUMMARY_TIME}")
    
    # Storage configuration
    print("\n💾 儲存配置:")
    print(f"  資料保留天數: {Config.STORE_RETENTION_DAYS} 天")
    
    # Health check configuration
    print("\n🏥 健康檢查配置:")
    print(f"  埠號: {Config.HEALTH_CHECK_PORT}")
    
    print("\n" + "=" * 50)
    print("✅ 配置檢查完成！")
    
    # Configuration recommendations
    print("\n💡 配置建議:")
    
    if not allowlist_ids and not allowlist_names:
        print("  - 建議設定 CHANNEL_ALLOWLIST_IDS 來限制監控的頻道")
        print("  - 這可以減少 API 使用量和提高效能")
    
    if "pro" in Config.GEMINI_MODEL.lower():
        print("  - 建議使用 gemini-1.5-flash 模型以節省配額")
    
    if Config.MAX_TOKENS_PER_SUMMARY > 1000:
        print("  - 建議將 MAX_TOKENS_PER_SUMMARY 設為 1000 以符合免費版本限制")
    
    return True


if __name__ == "__main__":
    success = validate_configuration()
    sys.exit(0 if success else 1)
