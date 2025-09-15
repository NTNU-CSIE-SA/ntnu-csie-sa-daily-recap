"""Google Gemini integration for message summarization."""

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import google.generativeai as genai
from tenacity import retry, stop_after_attempt, wait_exponential

from src.utils.config import Config
from src.utils.logging import get_logger

logger = get_logger(__name__)


class GeminiSummarizer:
    """Handles message summarization using Google Gemini."""

    def __init__(self) -> None:
        """Initialize the Gemini summarizer."""
        self.config = Config()
        self._setup_gemini()
        self.prompt_template = self._load_prompt_template()

    def _setup_gemini(self) -> None:
        """Set up Gemini API configuration."""
        genai.configure(api_key=self.config.GEMINI_API_KEY)
        
        # Configure generation parameters
        generation_config = {
            "temperature": self.config.TEMPERATURE,
            "top_p": 0.95,
            "top_k": 64,
            "max_output_tokens": self.config.MAX_TOKENS_PER_SUMMARY,
        }
        
        # Use configured model (default: gemini-2.0-flash-exp)
        model_name = self.config.GEMINI_MODEL
        
        self.model = genai.GenerativeModel(
            model_name=model_name,
            generation_config=generation_config
        )
        
        logger.info("Gemini API configured", model=model_name)

    def _load_prompt_template(self) -> str:
        """Load prompt template from file.
        
        Returns:
            Prompt template string
        """
        prompt_file = Path("src/llm/prompt.md")
        if prompt_file.exists():
            return prompt_file.read_text(encoding="utf-8")
        else:
            logger.warning("Prompt template file not found, using default")
            return self._get_default_prompt_template()

    def _get_default_prompt_template(self) -> str:
        """Get default prompt template if file not found.
        
        Returns:
            Default prompt template
        """
        return """
你是一個專業的 Discord 頻道訊息分析師。請分析以下訊息內容，並生成結構化的摘要。

## 輸出要求
請按照以下格式生成摘要：

### 🔥 重點內容（Top 3）

1. [最重要的討論或決議，一句話概括]
2. [次重要的技術討論，一句話概括]
3. [其他重要內容，一句話概括]

### 👥 關鍵參與者

- username1: [主要貢獻，簡短描述]
- username2: [主要貢獻，簡短描述]

### 🔗 重要連結

- [相關連結1]
- [相關連結2]

### ⚠️ 待辦事項

- [ ] [具體的待辦項目1]
- [ ] [具體的待辦項目2]

### 💡 技術重點

- [技術討論重點1，簡短描述]
- [技術討論重點2，簡短描述]
"""

    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=2, min=10, max=120)
    )
    async def summarize_chunks(
        self, 
        chunks: List[Dict[str, Any]], 
        date: datetime
    ) -> List[Dict[str, Any]]:
        """Summarize message chunks using map-reduce pattern.
        
        Args:
            chunks: List of message chunks
            date: Target date for summarization
            
        Returns:
            List of chunk summaries
        """
        logger.info("Starting chunk summarization", chunk_count=len(chunks))
        
        # For free tier, limit concurrent requests and add delays
        semaphore = asyncio.Semaphore(1)  # Only 1 concurrent request for free tier
        
        async def summarize_single_chunk(chunk: Dict[str, Any]) -> Dict[str, Any]:
            async with semaphore:
                try:
                    return await self._summarize_single_chunk(chunk, date)
                except GeminiError as e:
                    if "配額" in str(e) or "quota" in str(e).lower():
                        # Fallback to simple summary for quota exceeded
                        logger.warning("Using fallback summary due to quota limit", chunk_id=chunk.get("chunk_id", 0))
                        return await self._create_fallback_summary(chunk, date)
                    else:
                        raise
                except Exception as e:
                    logger.error("Failed to summarize chunk", chunk_id=chunk.get("chunk_id", 0), error=str(e))
                    # Create fallback summary
                    return await self._create_fallback_summary(chunk, date)
        
        # Process chunks sequentially for free tier to avoid rate limits
        valid_summaries = []
        for i, chunk in enumerate(chunks):
            try:
                summary = await summarize_single_chunk(chunk)
                valid_summaries.append(summary)
                
                # Add delay between requests for free tier
                if i < len(chunks) - 1:
                    await asyncio.sleep(5)  # 5 second delay between requests
                    
            except Exception as e:
                logger.error("Failed to process chunk", chunk_id=i, error=str(e))
                # Create fallback summary
                fallback = await self._create_fallback_summary(chunk, date)
                valid_summaries.append(fallback)
        
        logger.info("Chunk summarization completed", 
                   successful=len(valid_summaries), 
                   failed=len(chunks) - len(valid_summaries))
        
        return valid_summaries

    async def _summarize_single_chunk(
        self, 
        chunk: Dict[str, Any], 
        date: datetime
    ) -> Dict[str, Any]:
        """Summarize a single chunk of messages.
        
        Args:
            chunk: Message chunk to summarize
            date: Target date
            
        Returns:
            Chunk summary
        """
        chunk_id = chunk.get("chunk_id", 0)
        messages = chunk.get("messages", [])
        channel_summary = chunk.get("channel_summary", {})
        
        # Prepare messages text
        messages_text = self._format_messages_for_llm(messages)
        
        # Prepare prompt with channel links
        prompt = self._prepare_chunk_prompt(
            messages_text, 
            channel_summary, 
            date
        )
        
        # Generate summary
        try:
            response = await self._generate_text(prompt)
            
            return {
                "chunk_id": chunk_id,
                "summary": response,
                "channel_summary": channel_summary,
                "message_count": len(messages),
                "timestamp": datetime.now().isoformat(),
            }
        except Exception as e:
            logger.error("Failed to summarize chunk", chunk_id=chunk_id, error=str(e))
            raise

    async def summarize_global(
        self, 
        chunk_summaries: List[Dict[str, Any]], 
        date: datetime
    ) -> str:
        """Generate global summary from chunk summaries.
        
        Args:
            chunk_summaries: List of chunk summaries
            date: Target date
            
        Returns:
            Global summary text
        """
        logger.info("Starting global summarization", 
                   chunk_count=len(chunk_summaries))
        
        # Check if we have any summaries to work with
        if not chunk_summaries:
            logger.info("No chunk summaries provided, returning empty summary")
            return self._create_empty_summary(date)
        
        # Prepare channel summaries
        channel_summaries = self._format_channel_summaries(chunk_summaries)
        
        # Prepare global prompt
        prompt = self._prepare_global_prompt(channel_summaries, date)
        
        # Generate global summary
        try:
            global_summary = await self._generate_text(prompt)
            logger.info("Global summarization completed")
            return global_summary
        except Exception as e:
            logger.error("Failed to generate global summary", error=str(e))
            raise

    def _format_messages_for_llm(self, messages: List[Dict[str, Any]]) -> str:
        """Format messages for LLM processing.
        
        Args:
            messages: List of message dictionaries
            
        Returns:
            Formatted messages text
        """
        formatted_messages = []
        
        for message in messages:
            # Format message header
            author = message.get("author", {})
            author_name = author.get("display_name", author.get("name", "Unknown"))
            timestamp = message.get("timestamp", "")
            channel = message.get("channel", "unknown")
            
            # Format message content
            content = message.get("content", "")
            if not content:
                content = "[無文字內容]"
            
            # Add attachment info
            attachments = message.get("attachments", [])
            if attachments:
                attachment_names = [att.get("filename", "unknown") for att in attachments]
                content += f" [附件: {', '.join(attachment_names)}]"
            
            # Add embed info
            embeds = message.get("embeds", [])
            if embeds:
                embed_titles = [emb.get("title", "") for emb in embeds if emb.get("title")]
                if embed_titles:
                    content += f" [嵌入: {', '.join(embed_titles)}]"
            
            # Format reaction info
            reactions = message.get("reactions", [])
            if reactions:
                reaction_text = " ".join([f"{r.get('emoji', '')}({r.get('count', 0)})" for r in reactions])
                content += f" [反應: {reaction_text}]"
            
            formatted_message = f"[{timestamp}] #{channel} {author_name}: {content}"
            formatted_messages.append(formatted_message)
        
        return "\n".join(formatted_messages)

    def _prepare_chunk_prompt(
        self, 
        messages_text: str, 
        channel_summary: Dict[str, Any], 
        date: datetime
    ) -> str:
        """Prepare prompt for chunk summarization.
        
        Args:
            messages_text: Formatted messages text
            channel_summary: Channel summary information
            date: Target date
            
        Returns:
            Formatted prompt
        """
        channels = channel_summary.get("channels", ["unknown"])
        channel_links = channel_summary.get("channel_links", [])
        authors = channel_summary.get("authors", [])
        message_count = channel_summary.get("total_messages", 0)
        time_range = channel_summary.get("time_range", {})
        
        # Create channel info with links
        channel_info = []
        for i, channel in enumerate(channels):
            if i < len(channel_links) and channel_links[i]:
                channel_info.append(f"{channel} {channel_links[i]}")
            else:
                channel_info.append(channel)
        
        prompt = f"""
你是一個專業的 Discord 頻道訊息分析師。請分析以下訊息內容，並生成結構化的摘要。

### 輸入資料
- 頻道：{', '.join(channel_info)}
- 時間範圍：{time_range.get('start', '')} 到 {time_range.get('end', '')}
- 訊息數量：{message_count}
- 參與者：{', '.join(authors)}

### 訊息內容
```
{messages_text}
```

### 輸出要求
請按照以下格式生成摘要：

## 📊 頻道摘要：{', '.join(channel_info)}

### 🔥 重點內容（Top 3）

1. [最重要的討論或決議，一句話概括]
2. [次重要的技術討論，一句話概括]
3. [其他重要內容，一句話概括]

### 👥 關鍵參與者

- username1: [主要貢獻，簡短描述]
- username2: [主要貢獻，簡短描述]

### 🔗 重要連結

- [相關連結1]
- [相關連結2]

### ⚠️ 待辦事項

- [ ] [具體的待辦項目1]
- [ ] [具體的待辦項目2]

### 💡 技術重點

- [技術討論重點1，簡短描述]
- [技術討論重點2，簡短描述]

---

## Discord 格式要求

**重要：輸出內容將在 Discord 中顯示，請遵循以下格式規範：**

1. **標題格式**：使用 `--- #` 而非 `---#`（注意空格）

2. **標題位置**：所有 `###` 和 `##` 標題必須從行首開始，前面不能有任何內容

3. **用戶提及**：不要使用 @mention，直接顯示用戶名（如：`username: 內容`）

4. **頻道連結**：使用 Discord 頻道連結格式 `<#channel_id>`

5. **表情符號**：使用 Discord 支援的表情符號，避免過多

6. **列表格式**：使用標準 Markdown 列表格式

7. **連結處理**：使用標準 Markdown 連結格式 `[文字](URL)`

8. **長度控制**：考慮 Discord 訊息長度限制（2000 字符），保持簡潔明瞭

9. **簡潔性**：每個項目用一句話概括，避免冗長描述

10. **去重性**：相同內容只出現一次，避免重複

11. **重點性**：只列出真正重要和有意義的內容

**注意事項：**

1. 中文優先，技術名詞可保留原文

2. 避免重複的連結和冗餘訊息

3. 待辦事項要具體且可執行

4. 重點關注當日的重要內容

5. 保持技術討論的專業性和準確性

6. **禁止使用 Markdown 代碼塊**：不要使用 ```markdown 或任何代碼塊格式

7. **禁止輸出其他內容**：只輸出要求的格式，不要添加額外的說明或代碼

8. **簡潔原則**：每個項目用一句話概括，避免冗長描述

9. **去重原則**：相同內容只出現一次，避免重複

10. **重點突出**：只列出真正重要和有意義的內容
"""
        return prompt

    def _format_channel_summaries(
        self, 
        chunk_summaries: List[Dict[str, Any]]
    ) -> str:
        """Format channel summaries for global summarization.
        
        Args:
            chunk_summaries: List of chunk summaries
            
        Returns:
            Formatted channel summaries text
        """
        formatted_summaries = []
        
        for summary in chunk_summaries:
            chunk_id = summary.get("chunk_id", 0)
            summary_text = summary.get("summary", "")
            channel_summary = summary.get("channel_summary", {})
            channels = channel_summary.get("channels", ["unknown"])
            channel_links = channel_summary.get("channel_links", [])
            
            # Create channel links if available
            channel_info = []
            for i, channel in enumerate(channels):
                if i < len(channel_links) and channel_links[i]:
                    channel_info.append(f"{channel} {channel_links[i]}")
                else:
                    channel_info.append(channel)
            
            formatted_summary = f"""
## 頻道：{', '.join(channel_info)}
{summary_text}
"""
            formatted_summaries.append(formatted_summary)
        
        return "\n".join(formatted_summaries)

    async def summarize_channel(
        self, 
        chunk_summaries: List[Dict[str, Any]], 
        date: datetime,
        channel_id: int
    ) -> Dict[str, Any]:
        """Generate summary for a specific channel.
        
        Args:
            chunk_summaries: List of chunk summaries for the channel
            date: Target date
            channel_id: Channel ID
            
        Returns:
            Channel summary dictionary
        """
        logger.info("Starting channel summarization", 
                   channel_id=channel_id,
                   chunk_count=len(chunk_summaries))
        
        # Check if we have any summaries to work with
        if not chunk_summaries:
            logger.info("No chunk summaries provided for channel", channel_id=channel_id)
            return {
                "channel_id": channel_id,
                "summary": self._create_empty_channel_summary(date, channel_id),
                "message_count": 0,
                "timestamp": datetime.now().isoformat()
            }
        
        # Prepare channel summaries
        channel_summaries = self._format_channel_summaries(chunk_summaries)
        
        # Prepare channel prompt
        prompt = self._prepare_channel_prompt(channel_summaries, date, channel_id)
        
        # Generate channel summary
        try:
            response = await self._generate_text(prompt)
            
            # Get message count from chunk summaries
            total_messages = sum(chunk.get("message_count", 0) for chunk in chunk_summaries)
            
            logger.info("Channel summarization completed", 
                       channel_id=channel_id,
                       message_count=total_messages)
            
            return {
                "channel_id": channel_id,
                "summary": response,
                "message_count": total_messages,
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error("Channel summarization failed", 
                        channel_id=channel_id, 
                        error=str(e))
            # Return fallback summary
            return {
                "channel_id": channel_id,
                "summary": self._create_fallback_channel_summary(chunk_summaries, date, channel_id),
                "message_count": sum(chunk.get("message_count", 0) for chunk in chunk_summaries),
                "timestamp": datetime.now().isoformat()
            }

    async def summarize_global_from_channels(
        self, 
        channel_summaries: List[Dict[str, Any]], 
        date: datetime
    ) -> str:
        """Generate global summary from channel summaries.
        
        Args:
            channel_summaries: List of channel summaries
            date: Target date
            
        Returns:
            Global summary text
        """
        logger.info("Starting global summarization from channels", 
                   channel_count=len(channel_summaries))
        
        # Check if we have any channel summaries to work with
        if not channel_summaries:
            logger.info("No channel summaries provided, returning empty summary")
            return self._create_empty_summary(date)
        
        # Prepare channel summaries text
        channel_summaries_text = self._format_channel_summaries_for_global(channel_summaries)
        
        # Prepare global prompt
        prompt = self._prepare_global_prompt_from_channels(channel_summaries_text, date)
        
        # Generate global summary
        try:
            response = await self._generate_text(prompt)
            logger.info("Global summarization from channels completed")
            return response
            
        except Exception as e:
            logger.error("Global summarization from channels failed", error=str(e))
            # Return fallback summary
            return self._create_fallback_global_summary(channel_summaries, date)

    async def summarize_thread(
        self, 
        messages: List[Dict[str, Any]], 
        date: datetime,
        channel_id: int,
        thread_info: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate summary for a specific thread.
        
        Args:
            messages: List of preprocessed messages
            date: Target date
            channel_id: Channel ID
            thread_info: Thread information
            
        Returns:
            Thread summary dictionary
        """
        logger.info("Starting thread summarization", 
                   channel_id=channel_id,
                   thread_name=thread_info.get('name', 'main'),
                   message_count=len(messages))
        
        # Check if we have any messages to work with
        if not messages:
            logger.info("No messages provided for thread, skipping", 
                       thread_name=thread_info.get('name', 'main'))
            return None  # Return None to indicate empty thread should be skipped
        
        # Prepare thread prompt
        prompt = self._prepare_thread_prompt(messages, date, channel_id, thread_info)
        
        # Generate thread summary
        try:
            response = await self._generate_text(prompt)
            
            logger.info("Thread summarization completed", 
                       channel_id=channel_id,
                       thread_name=thread_info.get('name', 'main'),
                       message_count=len(messages))
            
            return {
                "channel_id": channel_id,
                "thread_info": thread_info,
                "summary": response,
                "message_count": len(messages),
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error("Thread summarization failed", 
                        channel_id=channel_id,
                        thread_name=thread_info.get('name', 'main'),
                        error=str(e))
            # Return fallback summary
            return {
                "channel_id": channel_id,
                "thread_info": thread_info,
                "summary": self._create_fallback_thread_summary(messages, date, channel_id, thread_info),
                "message_count": len(messages),
                "timestamp": datetime.now().isoformat()
            }

    async def summarize_global_from_threads(
        self, 
        thread_summaries: List[Dict[str, Any]], 
        date: datetime
    ) -> str:
        """Generate global summary from thread summaries.
        
        Args:
            thread_summaries: List of thread summaries
            date: Target date
            
        Returns:
            Global summary text
        """
        logger.info("Starting global summarization from threads", 
                   thread_count=len(thread_summaries))
        
        # Check if we have any thread summaries to work with
        if not thread_summaries:
            logger.info("No thread summaries provided, returning empty summary")
            return self._create_empty_summary(date)
        
        # Prepare thread summaries text
        thread_summaries_text = self._format_thread_summaries_for_global(thread_summaries)
        
        # Prepare global prompt
        prompt = self._prepare_global_prompt_from_threads(thread_summaries_text, date)
        
        # Generate global summary
        try:
            response = await self._generate_text(prompt)
            logger.info("Global summarization from threads completed")
            return response
            
        except Exception as e:
            logger.error("Global summarization from threads failed", error=str(e))
            # Return fallback summary
            return self._create_fallback_global_summary_from_threads(thread_summaries, date)

    def _create_empty_summary(self, date: datetime) -> str:
        """Create an empty summary when no messages are found.
        
        Args:
            date: Target date
            
        Returns:
            Empty summary text
        """
        return f"""# 📅 每日總結 - {date.strftime('%Y-%m-%d')}

## 📊 統計資訊
- 日期: {date.strftime('%Y年%m月%d日')}
- 總頻道數: 0
- 總訊息數: 0
- 狀態: 當日無訊息活動

---

## ℹ️ 說明
今日在監控的頻道中沒有發現任何訊息，因此無法生成詳細總結。

            如果您認為應該有訊息，請檢查：
            1. 頻道監控設定是否正確
            2. 機器人是否有頻道讀取權限
            3. 目標日期是否正確
            """

    def _create_empty_channel_summary(self, date: datetime, channel_id: int) -> str:
        """Create an empty summary for a specific channel.
        
        Args:
            date: Target date
            channel_id: Channel ID
            
        Returns:
            Empty channel summary text
        """
        return f"""## 📊 頻道摘要：<#{channel_id}>

### 🔥 重點內容
當日無訊息活動

### 👥 關鍵參與者
無

### 🔗 重要連結
無

### ⚠️ 待辦事項
無

### 💡 技術重點
無"""

    def _create_fallback_channel_summary(
        self, 
        chunk_summaries: List[Dict[str, Any]], 
        date: datetime, 
        channel_id: int
    ) -> str:
        """Create a fallback summary for a channel when AI fails.
        
        Args:
            chunk_summaries: List of chunk summaries
            date: Target date
            channel_id: Channel ID
            
        Returns:
            Fallback channel summary text
        """
        total_messages = sum(chunk.get("message_count", 0) for chunk in chunk_summaries)
        
        return f"""## 📊 頻道摘要：<#{channel_id}>

### 🔥 重點內容
- 當日共有 {total_messages} 則訊息
- AI 摘要暫時無法使用，請查看原始訊息

### 👥 關鍵參與者
無法分析

### 🔗 重要連結
無法分析

### ⚠️ 待辦事項
無法分析

### 💡 技術重點
無法分析"""

    def _create_fallback_global_summary(
        self, 
        channel_summaries: List[Dict[str, Any]], 
        date: datetime
    ) -> str:
        """Create a fallback global summary when AI fails.
        
        Args:
            channel_summaries: List of channel summaries
            date: Target date
            
        Returns:
            Fallback global summary text
        """
        total_messages = sum(channel.get("message_count", 0) for channel in channel_summaries)
        channel_count = len(channel_summaries)
        
        return f"""# 📅 每日總結 - {date.strftime('%Y-%m-%d')}

## 📊 統計資訊
- 日期: {date.strftime('%Y年%m月%d日')}
- 總頻道數: {channel_count}
- 總訊息數: {total_messages}
- 狀態: AI 摘要暫時無法使用

## 🌟 今日重點
無法生成詳細摘要，請查看各頻道原始訊息。

## 📊 各頻道摘要
{self._format_channel_summaries_for_global(channel_summaries)}

## ✅ 待辦事項
無法分析

## 🔗 重要連結
無法分析

## 💡 技術亮點
無法分析"""

    def _format_channel_summaries_for_global(
        self, 
        channel_summaries: List[Dict[str, Any]]
    ) -> str:
        """Format channel summaries for global summarization.
        
        Args:
            channel_summaries: List of channel summaries
            
        Returns:
            Formatted channel summaries text
        """
        formatted_summaries = []
        
        for channel_summary in channel_summaries:
            channel_id = channel_summary.get("channel_id", 0)
            summary_text = channel_summary.get("summary", "")
            message_count = channel_summary.get("message_count", 0)
            
            formatted_summary = f"""
## 頻道：<#{channel_id}>
**訊息數：{message_count}**

{summary_text}
"""
            formatted_summaries.append(formatted_summary)
        
        return "\n".join(formatted_summaries)

    def _prepare_channel_prompt(
        self, 
        channel_summaries: str, 
        date: datetime, 
        channel_id: int
    ) -> str:
        """Prepare prompt for channel summarization.
        
        Args:
            channel_summaries: Formatted channel summaries
            date: Target date
            channel_id: Channel ID
            
        Returns:
            Formatted channel prompt
        """
        date_str = date.strftime("%Y-%m-%d")
        
        prompt = f"""
你是一個專業的 Discord 頻道分析師。請基於以下頻道的訊息摘要，生成該頻道的詳細總結。

### 輸入資料
- 日期：{date_str}
- 頻道：<#{channel_id}>
- 頻道摘要：

{channel_summaries}

### 輸出要求
請按照以下格式生成頻道總結：

## 📊 頻道摘要：<#{channel_id}>

### 🔥 重點內容（Top 3）

1. [最重要的討論或決議，一句話概括]
2. [次重要的技術討論，一句話概括]
3. [其他重要內容，一句話概括]

### 👥 關鍵參與者

- username1: [主要貢獻，簡短描述]
- username2: [主要貢獻，簡短描述]

### 🔗 重要連結

- [相關連結1]
- [相關連結2]

### ⚠️ 待辦事項

- [ ] [具體的待辦項目1]
- [ ] [具體的待辦項目2]

### 💡 技術重點

- [技術討論重點1，簡短描述]
- [技術討論重點2，簡短描述]

---

## Discord 格式要求

**重要：輸出內容將在 Discord 中顯示，請遵循以下格式規範：**

1. **標題格式**：使用 `--- #` 而非 `---#`（注意空格）

2. **標題位置**：所有 `###` 和 `##` 標題必須從行首開始，前面不能有任何內容

3. **用戶提及**：不要使用 @mention，直接顯示用戶名（如：`username: 內容`）

4. **頻道連結**：使用 Discord 頻道連結格式 `<#channel_id>`

5. **表情符號**：使用 Discord 支援的表情符號，避免過多

6. **列表格式**：使用標準 Markdown 列表格式

7. **連結處理**：使用標準 Markdown 連結格式 `[文字](URL)`

8. **長度控制**：考慮 Discord 訊息長度限制（2000 字符），保持簡潔明瞭

9. **簡潔性**：每個項目用一句話概括，避免冗長描述

10. **去重性**：相同內容只出現一次，避免重複

11. **重點性**：只列出真正重要和有意義的內容

**注意事項：**

1. 中文優先，技術名詞可保留原文

2. 避免重複的連結和冗餘訊息

3. 待辦事項要具體且可執行

4. 重點關注當日的重要內容

5. 保持技術討論的專業性和準確性

6. **禁止使用 Markdown 代碼塊**：不要使用 ```markdown 或任何代碼塊格式

7. **禁止輸出其他內容**：只輸出要求的格式，不要添加額外的說明或代碼

8. **簡潔原則**：每個項目用一句話概括，避免冗長描述

9. **去重原則**：相同內容只出現一次，避免重複

10. **重點突出**：只列出真正重要和有意義的內容
"""
        return prompt

    def _prepare_global_prompt_from_channels(
        self, 
        channel_summaries: str, 
        date: datetime
    ) -> str:
        """Prepare prompt for global summarization from channels.
        
        Args:
            channel_summaries: Formatted channel summaries
            date: Target date
            
        Returns:
            Formatted global prompt
        """
        date_str = date.strftime("%Y-%m-%d")
        
        prompt = f"""
你是一個專業的 Discord 伺服器分析師。請基於以下各頻道的摘要，生成全域彙總報告。

### 輸入資料
- 日期：{date_str}
- 頻道摘要：

{channel_summaries}

### 輸出要求
請按照以下格式生成全域彙總：

# 📅 每日總結 - {date_str}

## 🌟 今日重點

### 🎯 主要決議

1. [最重要的決議，一句話概括]
2. [次重要的決議，一句話概括]

### 🔥 熱門討論

1. [最熱門的討論話題，一句話概括]
2. [次熱門的討論話題，一句話概括]

### 👥 活躍參與者

- username1: [主要貢獻，簡短描述]
- username2: [主要貢獻，簡短描述]

## 📊 各頻道摘要

{channel_summaries}

## ✅ 待辦事項

- [ ] [緊急且重要的待辦項目]
- [ ] [一般待辦項目1]
- [ ] [一般待辦項目2]

## 🔗 重要連結

- [技術相關連結1]
- [文件相關連結1]

## 💡 技術亮點

- [新工具或技術討論，簡短描述]
- [技術問題解決方案，簡短描述]
- [架構討論重點，簡短描述]

---

## Discord 格式要求

**重要：輸出內容將在 Discord 中顯示，請遵循以下格式規範：**

1. **標題格式**：使用 `--- #` 而非 `---#`（注意空格）

2. **標題位置**：所有 `###` 和 `##` 標題必須從行首開始，前面不能有任何內容

3. **用戶提及**：不要使用 @mention，直接顯示用戶名（如：`username: 內容`）

4. **頻道連結**：使用 Discord 頻道連結格式 `<#channel_id>`

5. **表情符號**：使用 Discord 支援的表情符號，避免過多

6. **列表格式**：使用標準 Markdown 列表格式

7. **連結處理**：使用標準 Markdown 連結格式 `[文字](URL)`

8. **長度控制**：考慮 Discord 訊息長度限制（2000 字符），保持簡潔明瞭

9. **簡潔性**：每個項目用一句話概括，避免冗長描述

10. **去重性**：相同內容只出現一次，避免重複

11. **重點性**：只列出真正重要和有意義的內容

**注意事項：**

1. 中文優先，技術名詞可保留原文

2. 避免重複的連結和冗餘訊息

3. 待辦事項要具體且可執行

4. 重點關注當日的重要內容

5. 保持技術討論的專業性和準確性

6. **禁止使用 Markdown 代碼塊**：不要使用 ```markdown 或任何代碼塊格式

7. **禁止輸出其他內容**：只輸出要求的格式，不要添加額外的說明或代碼

8. **簡潔原則**：每個項目用一句話概括，避免冗長描述

9. **去重原則**：相同內容只出現一次，避免重複

10. **重點突出**：只列出真正重要和有意義的內容
"""
        return prompt

    def _prepare_global_prompt(
        self, 
        channel_summaries: str, 
        date: datetime
    ) -> str:
        """Prepare prompt for global summarization.
        
        Args:
            channel_summaries: Formatted channel summaries
            date: Target date
            
        Returns:
            Formatted global prompt
        """
        date_str = date.strftime("%Y-%m-%d")
        
        prompt = f"""
你是一個專業的 Discord 伺服器分析師。請基於以下各頻道的摘要，生成全域彙總報告。

### 輸入資料
- 日期：{date_str}
- 頻道摘要：

{channel_summaries}

### 輸出要求
請按照以下格式生成全域彙總：

# 📅 每日總結 - {date_str}

## 🌟 今日重點

### 🎯 主要決議

1. [最重要的決議，一句話概括]
2. [次重要的決議，一句話概括]

### 🔥 熱門討論

1. [最熱門的討論話題，一句話概括]
2. [次熱門的討論話題，一句話概括]

### 👥 活躍參與者

- username1: [主要貢獻，簡短描述]
- username2: [主要貢獻，簡短描述]

## 📊 各頻道摘要

{channel_summaries}

## ✅ 待辦事項

- [ ] [緊急且重要的待辦項目]
- [ ] [一般待辦項目1]
- [ ] [一般待辦項目2]

## 🔗 重要連結

- [技術相關連結1]
- [文件相關連結1]

## 💡 技術亮點

- [新工具或技術討論，簡短描述]
- [技術問題解決方案，簡短描述]
- [架構討論重點，簡短描述]

---

## Discord 格式要求

**重要：輸出內容將在 Discord 中顯示，請遵循以下格式規範：**

1. **標題格式**：使用 `--- #` 而非 `---#`（注意空格）

2. **標題位置**：所有 `###` 和 `##` 標題必須從行首開始，前面不能有任何內容

3. **用戶提及**：不要使用 @mention，直接顯示用戶名（如：`username: 內容`）

4. **頻道連結**：使用 Discord 頻道連結格式 `<#channel_id>`

5. **表情符號**：使用 Discord 支援的表情符號，避免過多

6. **列表格式**：使用標準 Markdown 列表格式

7. **連結處理**：使用標準 Markdown 連結格式 `[文字](URL)`

8. **長度控制**：考慮 Discord 訊息長度限制（2000 字符），保持簡潔明瞭

9. **簡潔性**：每個項目用一句話概括，避免冗長描述

10. **去重性**：相同內容只出現一次，避免重複

11. **重點性**：只列出真正重要和有意義的內容

**注意事項：**
1. 中文優先，技術名詞可保留原文
2. 保留所有 @username 格式的提及
3. 避免重複的連結
4. 待辦事項要具體且可執行
5. 重點關注當日的重要內容
"""
        return prompt

    async def _generate_text(self, prompt: str) -> str:
        """Generate text using Gemini API.
        
        Args:
            prompt: Input prompt
            
        Returns:
            Generated text
        """
        try:
            # Run in thread pool to avoid blocking with timeout
            loop = asyncio.get_event_loop()
            response = await asyncio.wait_for(
                loop.run_in_executor(
                    None, 
                    lambda: self.model.generate_content(prompt)
                ),
                timeout=60.0  # 60 second timeout
            )
            
            if response.text:
                return response.text.strip()
            else:
                raise ValueError("Empty response from Gemini API")
                
        except asyncio.TimeoutError:
            logger.error("Gemini API request timed out after 60 seconds")
            raise GeminiError(
                "Gemini API 請求超時（60秒）。請檢查網路連線或稍後再試。",
                model=self.config.GEMINI_MODEL
            )
        except Exception as e:
            error_str = str(e)
            
            # Handle quota exceeded errors
            if "quota" in error_str.lower() or "429" in error_str:
                logger.error("Gemini API quota exceeded", error=error_str)
                raise GeminiError(
                    f"Gemini API 配額已達上限。免費版本限制：\n"
                    f"- 每分鐘請求數：15 次\n"
                    f"- 每天請求數：1,500 次\n"
                    f"- 每分鐘輸入 token：32,000\n"
                    f"請稍後再試或考慮升級到付費方案。\n"
                    f"詳細資訊：https://ai.google.dev/gemini-api/docs/rate-limits",
                    model=self.config.GEMINI_MODEL
                )
            elif "rate" in error_str.lower():
                logger.error("Gemini API rate limit exceeded", error=error_str)
                raise GeminiError(
                    f"Gemini API 請求頻率過高，請稍後再試。\n"
                    f"免費版本每分鐘最多 15 次請求。",
                    model=self.config.GEMINI_MODEL
                )
            else:
                logger.error("Gemini API error", error=error_str)
                raise GeminiError(f"Gemini API 錯誤: {error_str}", model=self.config.GEMINI_MODEL)

    async def _create_fallback_summary(
        self, 
        chunk: Dict[str, Any], 
        date: datetime
    ) -> Dict[str, Any]:
        """Create a simple fallback summary when API is unavailable.
        
        Args:
            chunk: Message chunk
            date: Target date
            
        Returns:
            Fallback summary
        """
        chunk_id = chunk.get("chunk_id", 0)
        messages = chunk.get("messages", [])
        channel_summary = chunk.get("channel_summary", {})
        
        # Create simple summary without AI
        channels = channel_summary.get("channels", ["unknown"])
        authors = channel_summary.get("authors", [])
        message_count = len(messages)
        
        # Extract basic info from messages
        content_samples = []
        for msg in messages[:5]:  # Take first 5 messages
            content = msg.get("content", "")
            if content and len(content) > 10:
                content_samples.append(content[:100] + "..." if len(content) > 100 else content)
        
        # Create simple summary
        summary_text = f"""
## 📊 頻道摘要：{', '.join(channels)}

### 📝 基本資訊
- 訊息數量：{message_count}
- 參與者：{', '.join(authors[:5])}
- 時間範圍：{channel_summary.get('time_range', {}).get('start', 'N/A')} 到 {channel_summary.get('time_range', {}).get('end', 'N/A')}

### 💬 訊息樣本
{chr(10).join(f"- {sample}" for sample in content_samples[:3])}

### ⚠️ 注意
此摘要為簡化版本，因為 AI 服務暫時不可用。請稍後重試以獲得完整摘要。
"""
        
        return {
            "chunk_id": chunk_id,
            "summary": summary_text.strip(),
            "channel_summary": channel_summary,
            "message_count": message_count,
            "timestamp": datetime.now().isoformat(),
            "fallback": True,
        }

    def _create_empty_thread_summary(self, date: datetime, channel_id: int, thread_info: Dict[str, Any]) -> str:
        """Create an empty summary for a specific thread.
        
        Args:
            date: Target date
            channel_id: Channel ID
            thread_info: Thread information
            
        Returns:
            Empty thread summary text
        """
        thread_name = thread_info.get('name', 'main')
        thread_type = thread_info.get('type', 'main_channel')
        
        if thread_type == 'main_channel':
            return f"""## 📊 頻道：<#{channel_id}>

**簡要說明：** 當日無訊息活動"""
        else:
            return f"""## 📊 討論串：{thread_name} (<#{thread_info.get('id', channel_id)}>)

**簡要說明：** 當日無訊息活動"""

    def _create_fallback_thread_summary(
        self, 
        messages: List[Dict[str, Any]], 
        date: datetime, 
        channel_id: int,
        thread_info: Dict[str, Any]
    ) -> str:
        """Create a fallback summary for a thread when AI fails.
        
        Args:
            messages: List of messages
            date: Target date
            channel_id: Channel ID
            thread_info: Thread information
            
        Returns:
            Fallback thread summary text
        """
        thread_name = thread_info.get('name', 'main')
        thread_type = thread_info.get('type', 'main_channel')
        
        # Extract basic info from messages
        authors = set()
        content_samples = []
        
        for msg in messages[:5]:  # Take first 5 messages
            author = msg.get("author", {})
            author_name = author.get("display_name", author.get("name", "Unknown"))
            authors.add(author_name)
            
            content = msg.get("content", "")
            if content and len(content) > 10:
                content_samples.append(content[:100] + "..." if len(content) > 100 else content)
        
        if thread_type == 'main_channel':
            return f"""## 📊 頻道：<#{channel_id}>

**簡要說明：** 當日共有 {len(messages)} 則訊息，AI 摘要暫時無法使用"""
        else:
            return f"""## 📊 討論串：{thread_name} (<#{thread_info.get('id', channel_id)}>)

**簡要說明：** 當日共有 {len(messages)} 則訊息，AI 摘要暫時無法使用"""

    def _prepare_thread_prompt(
        self, 
        messages: List[Dict[str, Any]], 
        date: datetime,
        channel_id: int,
        thread_info: Dict[str, Any]
    ) -> str:
        """Prepare prompt for thread summarization.
        
        Args:
            messages: List of preprocessed messages
            date: Target date
            channel_id: Channel ID
            thread_info: Thread information
            
        Returns:
            Formatted thread prompt
        """
        date_str = date.strftime("%Y-%m-%d")
        thread_name = thread_info.get('name', 'main')
        thread_type = thread_info.get('type', 'main_channel')
        
        # Format messages for LLM
        messages_text = self._format_messages_for_llm(messages)
        
        # Determine thread context
        if thread_type == 'main_channel':
            thread_context = f"頻道 <#{channel_id}>"
        elif thread_type == 'thread':
            thread_context = f"討論串 {thread_name} (<#{thread_info.get('id', channel_id)}>)"
        elif thread_type == 'forum_thread':
            thread_context = f"論壇討論串 {thread_name} (<#{thread_info.get('id', channel_id)}>)"
        else:
            thread_context = f"討論串 {thread_name} (<#{thread_info.get('id', channel_id)}>)"
        
        prompt = f"""
你是一個專業的 Discord 討論串分析師。請分析以下討論串的訊息內容，並生成簡要說明。

### 輸入資料
- 日期：{date_str}
- 討論串：{thread_context}
- 訊息數量：{len(messages)}

### 訊息內容
```
{messages_text}
```

### 輸出要求
請按照以下格式生成討論串總結：

[User1] 和 [User2] 在 {thread_context} 討論了 [某個事情]，結論是 [具體結論]/尚未有結論

---

## Discord 格式要求

**重要：輸出內容將在 Discord 中顯示，請遵循以下格式規範：**

1. **標題格式**：使用 `--- #` 而非 `---#`（注意空格）

2. **標題位置**：所有 `###` 和 `##` 標題必須從行首開始，前面不能有任何內容

3. **用戶提及**：不要使用 @mention，直接顯示用戶名（如：`username: 內容`）

4. **頻道連結**：使用 Discord 頻道連結格式 `<#channel_id>`

5. **表情符號**：使用 Discord 支援的表情符號，避免過多

6. **列表格式**：使用標準 Markdown 列表格式

7. **連結處理**：使用標準 Markdown 連結格式 `[文字](URL)`

8. **長度控制**：考慮 Discord 訊息長度限制（2000 字符），保持簡潔明瞭

9. **簡潔性**：每個項目用一句話概括，避免冗長描述

10. **去重性**：相同內容只出現一次，避免重複

11. **重點性**：只列出真正重要和有意義的內容

**注意事項：**

1. 中文優先，技術名詞可保留原文

2. 避免重複的連結和冗餘訊息

3. 待辦事項要具體且可執行

4. 重點關注當日的重要內容

5. 保持技術討論的專業性和準確性

6. **禁止使用 Markdown 代碼塊**：不要使用 ```markdown 或任何代碼塊格式

7. **禁止輸出其他內容**：只輸出要求的格式，不要添加額外的說明或代碼

8. **簡潔原則**：每個項目用一句話概括，避免冗長描述

9. **去重原則**：相同內容只出現一次，避免重複

10. **重點突出**：只列出真正重要和有意義的內容
"""
        return prompt

    def _format_thread_summaries_for_global(
        self, 
        thread_summaries: List[Dict[str, Any]]
    ) -> str:
        """Format thread summaries for global summarization.
        
        Args:
            thread_summaries: List of thread summaries
            
        Returns:
            Formatted thread summaries text
        """
        formatted_summaries = []
        
        for summary in thread_summaries:
            thread_info = summary.get("thread_info", {})
            summary_text = summary.get("summary", "")
            message_count = summary.get("message_count", 0)
            
            thread_name = thread_info.get('name', 'main')
            thread_type = thread_info.get('type', 'main_channel')
            thread_id = thread_info.get('id', 0)
            
            # Just return the summary text without title blocks
            formatted_summary = summary_text
            formatted_summaries.append(formatted_summary)
        
        return "\n".join(formatted_summaries)

    def _prepare_global_prompt_from_threads(
        self, 
        thread_summaries: str, 
        date: datetime
    ) -> str:
        """Prepare prompt for global summarization from threads.
        
        Args:
            thread_summaries: Formatted thread summaries
            date: Target date
            
        Returns:
            Formatted global prompt
        """
        date_str = date.strftime("%Y-%m-%d")
        
        prompt = f"""
你是一個專業的 Discord 伺服器分析師。請基於以下各討論串的摘要，生成全域彙總報告。

### 輸入資料
- 日期：{date_str}
- 討論串摘要：

{thread_summaries}

### 輸出要求
請按照以下格式生成全域彙總：

# 📅 每日總結 - {date_str}

## 🌟 今日重點

### 🎯 主要決議

1. [最重要的決議，一句話概括]
2. [次重要的決議，一句話概括]

### 🔥 熱門討論

1. [最熱門的討論話題，一句話概括]
2. [次熱門的討論話題，一句話概括]

### 👥 活躍參與者

- username1: [主要貢獻，簡短描述]
- username2: [主要貢獻，簡短描述]

## 📊 各討論串摘要

{thread_summaries}

## ✅ 待辦事項

- [ ] [緊急且重要的待辦項目]
- [ ] [一般待辦項目1]
- [ ] [一般待辦項目2]

## 🔗 重要連結

- [技術相關連結1]
- [文件相關連結1]

## 💡 技術亮點

- [新工具或技術討論，簡短描述]
- [技術問題解決方案，簡短描述]
- [架構討論重點，簡短描述]

---

## Discord 格式要求

**重要：輸出內容將在 Discord 中顯示，請遵循以下格式規範：**

1. **標題格式**：使用 `--- #` 而非 `---#`（注意空格）

2. **標題位置**：所有 `###` 和 `##` 標題必須從行首開始，前面不能有任何內容

3. **用戶提及**：不要使用 @mention，直接顯示用戶名（如：`username: 內容`）

4. **頻道連結**：使用 Discord 頻道連結格式 `<#channel_id>`

5. **表情符號**：使用 Discord 支援的表情符號，避免過多

6. **列表格式**：使用標準 Markdown 列表格式

7. **連結處理**：使用標準 Markdown 連結格式 `[文字](URL)`

8. **長度控制**：考慮 Discord 訊息長度限制（2000 字符），保持簡潔明瞭

9. **簡潔性**：每個項目用一句話概括，避免冗長描述

10. **去重性**：相同內容只出現一次，避免重複

11. **重點性**：只列出真正重要和有意義的內容

**注意事項：**

1. 中文優先，技術名詞可保留原文

2. 避免重複的連結和冗餘訊息

3. 待辦事項要具體且可執行

4. 重點關注當日的重要內容

5. 保持技術討論的專業性和準確性

6. **禁止使用 Markdown 代碼塊**：不要使用 ```markdown 或任何代碼塊格式

7. **禁止輸出其他內容**：只輸出要求的格式，不要添加額外的說明或代碼

8. **簡潔原則**：每個項目用一句話概括，避免冗長描述

9. **去重原則**：相同內容只出現一次，避免重複

10. **重點突出**：只列出真正重要和有意義的內容
"""
        return prompt

    def _create_fallback_global_summary_from_threads(
        self, 
        thread_summaries: List[Dict[str, Any]], 
        date: datetime
    ) -> str:
        """Create a fallback global summary from threads when AI fails.
        
        Args:
            thread_summaries: List of thread summaries
            date: Target date
            
        Returns:
            Fallback global summary text
        """
        total_messages = sum(thread.get("message_count", 0) for thread in thread_summaries)
        thread_count = len(thread_summaries)
        
        return f"""# 📅 每日總結 - {date.strftime('%Y-%m-%d')}

## 📊 統計資訊
- 日期: {date.strftime('%Y年%m月%d日')}
- 總討論串數: {thread_count}
- 總訊息數: {total_messages}
- 狀態: AI 摘要暫時無法使用

## 🌟 今日重點
無法生成詳細摘要，請查看各討論串原始訊息。

## 📊 各討論串摘要
{self._format_thread_summaries_for_global(thread_summaries)}

## ✅ 待辦事項
無法分析

## 🔗 重要連結
無法分析

## 💡 技術亮點
無法分析"""
