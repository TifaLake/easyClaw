"""
MiniClaw Configuration Example

Copy this file to config.py and customize with your API keys.
"""

import os

CONFIG = {
    # Workspace for sessions and files
    "workspace": "./data",
    
    # Default model configuration
    "model": "claude-3-5-sonnet-20241022",
    "provider": "anthropic",
    "fallback_providers": [],  # e.g., ["openrouter"]
    
    # LLM Provider configurations
    # At least one provider with valid API key is required
    "providers": {
        # Anthropic (Claude)
        "anthropic": {
            "api_key": os.getenv("ANTHROPIC_API_KEY", ""),
            "temperature": 0.7,
            "max_tokens": 4096,
        },
        
        # OpenAI (GPT-4, GPT-3.5)
        "openai": {
            "api_key": os.getenv("OPENAI_API_KEY", ""),
            "temperature": 0.7,
            "max_tokens": 4096,
        },
        
        # DeepSeek
        "deepseek": {
            "api_key": os.getenv("DEEPSEEK_API_KEY", ""),
            "api_base": "https://api.deepseek.com/v1",
            "temperature": 0.7,
            "max_tokens": 4096,
        },
        
        # OpenRouter (multi-model gateway)
        "openrouter": {
            "api_key": os.getenv("OPENROUTER_API_KEY", ""),
            "api_base": "https://openrouter.ai/api/v1",
            "extra_headers": {
                "HTTP-Referer": "https://miniclaw.local",
                "X-Title": "MiniClaw",
            },
        },
        
        # SiliconFlow (Chinese models)
        "siliconflow": {
            "api_key": os.getenv("SILICONFLOW_API_KEY", ""),
            "api_base": "https://api.siliconflow.cn/v1",
        },
    },
    
    # Container settings
    "container_image": "miniclaw-agent:latest",
    "timeout": 300,  # seconds per request
    
    # Memory consolidation
    "memory_threshold": 30000,  # tokens before consolidation
    
    # Heartbeat service
    "heartbeat_interval": 300,  # seconds between checks (5 minutes)
    
    # MCP Server configurations (optional)
    "mcp_servers": {
        # Example: filesystem server
        # "filesystem": {
        #     "command": "npx",
        #     "args": ["-y", "@modelcontextprotocol/server-filesystem", "/workspace"],
        # },
        # Example: SQLite server
        # "sqlite": {
        #     "command": "uvx",
        #     "args": ["-y", "mcp-server-sqlite", "--db-path", "/workspace/data.db"],
        # },
    },
    
    # Enable channels
    "channels": ["wechat"],  # Options: "wechat", "feishu", "telegram", "discord"
    
    # ==================== WeChat Configuration ====================
    "wechat": {
        # Bot nickname for @ mentions in groups
        "nickname": "MiniClaw",
        
        # Require @bot in group chats
        "require_at_in_group": True,
        
        # Optional: whitelist specific groups (empty = allow all)
        "allowed_groups": [
            # "Family Group",
            # "Test Group",
        ],
        
        # Optional: whitelist specific users (empty = allow all)
        "allowed_users": [
            # "wxid_xxxxxxxxxxxxxxxx",
        ],
    },
    
    # ==================== Feishu Configuration ====================
    "feishu": {
        # Get these from Feishu Open Platform (open.feishu.cn)
        "app_id": os.getenv("FEISHU_APP_ID", ""),
        "app_secret": os.getenv("FEISHU_APP_SECRET", ""),
        
        # Optional: for event encryption
        "encrypt_key": os.getenv("FEISHU_ENCRYPT_KEY", ""),
        "verification_token": os.getenv("FEISHU_VERIFICATION_TOKEN", ""),
        
        # Bot name for @ mentions
        "bot_name": "MiniClaw",
        
        # Optional: whitelist
        "allowed_chats": [
            # "oc_xxxxxxxxxxxxxxxx",
        ],
        "allowed_users": [
            # "ou_xxxxxxxxxxxxxxxx",
        ],
    },
    
    # ==================== Telegram Configuration ====================
    "telegram": {
        # Get from @BotFather
        "token": os.getenv("TELEGRAM_TOKEN", ""),
        
        # Bot username (auto-detected if not set)
        "bot_username": "",
        
        # Optional: whitelist
        "allowed_chats": [],  # Chat IDs
        "allowed_users": [],  # User IDs
    },
    
}
