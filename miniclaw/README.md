# MiniClaw

A minimal AI agent framework with Docker container isolation, SQLite persistence, and multi-model support.

## Features

- **🔒 Container Isolation**: Agent code runs in Docker containers for security
- **💾 SQLite Persistence**: Messages and sessions stored in SQLite database
- **🤖 Multi-Model Support**: Claude, GPT-4, DeepSeek, OpenRouter, SiliconFlow
- **💬 Multiple Channels**: WeChat, Feishu, Telegram
- **🔗 MCP Support**: Model Context Protocol for external tools
- **⚡ Subagents**: Parallel task execution with subagents
- **⏰ Scheduled Tasks**: Cron/interval/once task scheduling

## Quick Start

### 1. Installation

```bash
# Clone repository
git clone https://github.com/yourusername/miniclaw.git
cd miniclaw

# Install core dependencies
pip install -r requirements.txt

# Install channel-specific dependencies as needed:
pip install itchat-uos          # WeChat
pip install lark-oapi           # Feishu
pip install python-telegram-bot # Telegram
pip install discord.py          # Discord
```

### 2. Configuration

```bash
# Copy example config
cp config_example.py config.py

# Edit with your API keys
vim config.py
```

Set your API keys via environment variables or directly in `config.py`:

```bash
export ANTHROPIC_API_KEY="sk-ant-..."
export DEEPSEEK_API_KEY="sk-..."
export TELEGRAM_TOKEN="..."
export DISCORD_TOKEN="..."
```

### 3. Build Container Image

```bash
cd container
docker build -t miniclaw-agent:latest .
cd ..
```

### 4. Run

```bash
# Test setup
python test_setup.py

# Run with default config
python miniclaw.py

# Run with specific channel
python miniclaw.py --channel telegram
```

## Configuration

### WeChat Setup

1. Run the bot: `python miniclaw.py --channel wechat`
2. Scan the QR code with WeChat
3. Bot responds to direct messages and @mentions in groups

### Feishu Setup

1. Create a bot at [Feishu Open Platform](https://open.feishu.cn/)
2. Enable "Robot" capability and subscribe to message events
3. Copy App ID and App Secret to config
4. Run: `python miniclaw.py --channel feishu`

### Telegram Setup

1. Create bot with [@BotFather](https://t.me/botfather)
2. Copy token to config
3. Run: `python miniclaw.py --channel telegram`

### Heartbeat & Memory

MiniClaw includes automatic:

- **Memory Consolidation**: When conversations exceed 30K tokens, old messages are automatically summarized and archived
- **Heartbeat Service**: Periodic checks (every 5 minutes by default) for proactive tasks and reminders

### Model Configuration

```python
CONFIG = {
    "model": "claude-3-5-sonnet-20241022",
    "provider": "anthropic",
    
    "providers": {
        "anthropic": {"api_key": os.getenv("ANTHROPIC_API_KEY")},
        "openai": {"api_key": os.getenv("OPENAI_API_KEY")},
        "deepseek": {"api_key": "...", "api_base": "https://api.deepseek.com/v1"},
        "openrouter": {"api_key": "...", "api_base": "https://openrouter.ai/api/v1"},
    },
    
    # MCP Servers (optional)
    "mcp_servers": {
        "filesystem": {
            "command": "npx",
            "args": ["-y", "@modelcontextprotocol/server-filesystem", "/workspace"],
        },
    },
    
    "channels": ["telegram", "discord"],
}
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      Host Process                            │
│                   Python + SQLite                            │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  Channels ────────┐                                          │
│  ┌───────────┐    │         ┌──────────────┐                │
│  │ WeChat    │────┤         │              │                │
│  │ Feishu    │────┼────────▶│   Agent      │──▶ SQLite      │
│  │ Telegram  │────┤         │ Orchestrator │                │
│  │ Discord   │────┘         │              │                │
│  └───────────┘              └──────┬───────┘                │
│                                    │                        │
│                           ┌────────▼────────┐               │
│                           │ Docker Container│               │
│                           │ ┌─────────────┐ │               │
│                           │ │ Agent Runner│ │               │
│                           │ │ - Tools     │ │               │
│                           │ │ - MCP       │ │               │
│                           │ └─────────────┘ │               │
│                           └─────────────────┘               │
└─────────────────────────────────────────────────────────────┘
```

## Project Structure

```
miniclaw/
├── miniclaw.py          # Main entry point
├── config_example.py    # Configuration template
├── requirements.txt     # Dependencies
├── README.md            # This file
├── test_setup.py       # Setup verification
├── core/               # Core modules
│   ├── database.py     # SQLite operations
│   ├── container.py    # Docker management
│   ├── providers.py    # Multi-model LLM support
│   ├── agent.py        # Main orchestrator
│   ├── mcp.py          # MCP client
│   └── subagent.py     # Subagent management
├── channels/           # Messaging channels
│   ├── wechat.py       # WeChat integration
│   ├── feishu.py       # Feishu integration
│   ├── telegram.py     # Telegram integration
│   └── discord.py      # Discord integration
└── container/          # Docker container
    ├── Dockerfile
    └── runner.py       # In-container agent
```

## Available Tools

Inside the container, agents have access to:

| Tool | Description |
|------|-------------|
| `read_file` | Read files from workspace |
| `write_file` | Write files to workspace |
| `edit_file` | Edit files (find/replace) |
| `list_dir` | List directory contents |
| `execute_command` | Run shell commands (safe mode) |
| `web_search` | Search with DuckDuckGo |
| `fetch_url` | Fetch webpage content |
| `read_memory` | Read persistent memory |
| `write_memory` | Append to memory |
| MCP tools | External MCP server tools |

## Security

- **Container Isolation**: Agent runs in isolated Docker containers
- **Filesystem Restriction**: Access limited to `/workspace`
- **Resource Limits**: 512MB RAM, 1 CPU core per container
- **Command Safety**: Shell commands run in read-only safe mode
- **Timeout**: Containers killed after 5 minutes
- **API Key Protection**: Passed via environment variables

## Comparison with NanoBot

| Feature | NanoBot | MiniClaw |
|---------|---------|----------|
| **Lines of Code** | ~12,000 | ~4,000 |
| **Channels** | 10+ | 4 (focused) |
| **Container Isolation** | ❌ | ✅ |
| **SQLite** | ❌ (JSONL) | ✅ |
| **MCP Support** | ✅ | ✅ |
| **Subagents** | ✅ | ✅ |
| **Multi-Model** | ✅ (20+) | ✅ (5+) |
| **Web UI** | ❌ | ❌ |

## Troubleshooting

### Container fails to start
```bash
docker build -t miniclaw-agent:latest ./container
```

### WeChat login issues
- Delete `itchat.pkl` to force re-login
- Check WeChat account is not restricted

### MCP server not working
- Ensure MCP server command is installed (`npx`, `uvx`)
- Check MCP server logs in container

## License

MIT License
