# Architecture Overview

## System Components

### Core Modules

1. **Bot Module** (`src/bot/`)
   - `main.py`: Discord bot initialization and command handling
   - `post.py`: Message posting with rate limiting and chunking

2. **Ingestion Module** (`src/ingest/`)
   - `fetch.py`: Message collection from Discord channels
   - Handles allowlist/denylist filtering
   - Thread and attachment processing

3. **LLM Module** (`src/llm/`)
   - `gemini.py`: Google Gemini integration
   - Map-reduce summarization pipeline
   - `prompt.md`: Template for AI prompts

4. **Storage Module** (`src/store/`)
   - `store.py`: Data persistence abstraction
   - JSONL message storage
   - Retention policy management

5. **Scheduling Module** (`src/schedule/`)
   - `daily.py`: APScheduler integration
   - Cron job management
   - Timezone handling

6. **Utilities** (`src/utils/`)
   - `format.py`: Markdown formatting
   - `config.py`: Configuration management
   - `logging.py`: Structured logging

## Data Flow

```
Discord Messages → Ingest → Preprocess → LLM Summarize → Format → Post
     ↓              ↓           ↓            ↓           ↓        ↓
  Filtering    Normalization  Chunking   Map-Reduce  Markdown  Discord
```

## Storage Structure

```
data/
├── daily/
│   └── YYYY-MM-DD/
│       ├── messages.jsonl
│       └── summary.md
└── logs/
    └── app.log
```

## Configuration

Environment variables control:
- Discord credentials and channel settings
- Gemini API configuration
- Scheduling parameters
- Privacy and retention settings

## Deployment Options

1. **Native systemd**: Direct Python execution with systemd service
2. **Docker + systemd**: Containerized deployment with systemd management

## Security Features

- File system hardening (systemd)
- Network restrictions
- User isolation
- Secret management via environment files
