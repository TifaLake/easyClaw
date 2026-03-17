#!/usr/bin/env python3
"""
MiniClaw - Minimal AI Agent with Container Isolation

A lightweight AI agent framework with:
- Docker container isolation
- SQLite message persistence  
- Multi-model support (Claude, OpenAI, DeepSeek, etc.)
- WeChat and Feishu channels

Usage:
    python miniclaw.py --config config.py
"""

import argparse
import asyncio
import importlib.util
import sys
import os
from pathlib import Path

# Add package to path
sys.path.insert(0, str(Path(__file__).parent))

from core import AgentOrchestrator
from channels import WeChatChannel, FeishuChannel, TelegramChannel


def load_config(path: str) -> dict:
    """Load configuration from Python file."""
    config_path = Path(path)
    
    if not config_path.exists():
        print(f"Config file not found: {path}")
        print("Creating default config.py...")
        create_default_config(path)
        print(f"Please edit {path} with your API keys and run again.")
        sys.exit(1)
    
    spec = importlib.util.spec_from_file_location("config", config_path)
    config_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(config_module)
    
    if not hasattr(config_module, "CONFIG"):
        raise ValueError(f"Config file {path} must define CONFIG dict")
    
    return config_module.CONFIG


def create_default_config(path: str):
    """Create default configuration file."""
    config_content = '''"""
MiniClaw Configuration

Copy this file and customize for your setup.
"""

import os

CONFIG = {
    # Workspace for sessions and files
    "workspace": "./data",
    
    # Default model configuration
    "model": "claude-3-5-sonnet-20241022",
    "provider": "anthropic",
    "fallback_providers": ["openrouter"],  # Fallback if primary fails
    
    # LLM Provider configurations
    "providers": {
        "anthropic": {
            "api_key": os.getenv("ANTHROPIC_API_KEY", ""),
            # "api_base": "https://api.anthropic.com",  # Optional
            "temperature": 0.7,
            "max_tokens": 4096,
        },
        "openai": {
            "api_key": os.getenv("OPENAI_API_KEY", ""),
            # "api_base": "https://api.openai.com/v1",
        },
        "deepseek": {
            "api_key": os.getenv("DEEPSEEK_API_KEY", ""),
            "api_base": "https://api.deepseek.com/v1",
        },
        "openrouter": {
            "api_key": os.getenv("OPENROUTER_API_KEY", ""),
            "api_base": "https://openrouter.ai/api/v1",
            "extra_headers": {
                "HTTP-Referer": "https://miniclaw.local",
                "X-Title": "MiniClaw",
            },
        },
        "siliconflow": {
            "api_key": os.getenv("SILICONFLOW_API_KEY", ""),
            "api_base": "https://api.siliconflow.cn/v1",
        },
    },
    
    # Container settings
    "container_image": "miniclaw-agent:latest",
    "timeout": 300,  # seconds
    
    # Enable channels
    "channels": ["wechat"],  # Options: "wechat", "feishu"
    
    # WeChat Configuration
    "wechat": {
        # Scan QR code to login (no token needed)
        "nickname": "MiniClaw",  # Bot name for @ mentions
        "require_at_in_group": True,  # Require @bot in groups
        
        # Optional: whitelist groups to respond in
        "allowed_groups": [
            # "Family Group",
            # "Work Team",
        ],
        
        # Optional: whitelist users
        "allowed_users": [
            # "wxid_xxxxxxxx",
        ],
    },
    
    # Feishu Configuration
    "feishu": {
        "app_id": os.getenv("FEISHU_APP_ID", ""),
        "app_secret": os.getenv("FEISHU_APP_SECRET", ""),
        "encrypt_key": os.getenv("FEISHU_ENCRYPT_KEY", ""),
        "verification_token": os.getenv("FEISHU_VERIFICATION_TOKEN", ""),
        "bot_name": "MiniClaw",
        
        # Optional: whitelist
        "allowed_chats": [],
        "allowed_users": [],
    },
}
'''
    Path(path).write_text(config_content)


async def main():
    parser = argparse.ArgumentParser(
        description="MiniClaw - Minimal AI Agent with Container Isolation",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run with default config
  python miniclaw.py
  
  # Run with custom config
  python miniclaw.py --config myconfig.py
  
  # Run with WeChat only
  python miniclaw.py --channel wechat
  
  # Run with Feishu only
  python miniclaw.py --channel feishu
        """
    )
    parser.add_argument(
        "--config", 
        default="config.py",
        help="Configuration file path (default: config.py)"
    )
    parser.add_argument(
        "--channel",
        choices=["wechat", "feishu", "both"],
        help="Override channels to use"
    )
    args = parser.parse_args()
    
    try:
        # Load config
        config = load_config(args.config)
        
        # Override channels if specified
        if args.channel:
            if args.channel == "both":
                config["channels"] = ["wechat", "feishu"]
            else:
                config["channels"] = [args.channel]
        
        # Check API keys
        providers = config.get("providers", {})
        has_key = any(
            p.get("api_key") for p in providers.values()
        )
        if not has_key:
            print("Warning: No API keys configured!")
            print("Please set at least one provider API key in your config.")
            sys.exit(1)
        
        # Create orchestrator
        agent = AgentOrchestrator(config)
        
        # Register channels based on config
        enabled_channels = config.get("channels", [])
        
        if "wechat" in enabled_channels:
            try:
                wechat_config = config.get("wechat", {})
                wechat = WeChatChannel(wechat_config)
                agent.register_channel("wechat", wechat)
            except ImportError as e:
                print(f"Warning: Could not load WeChat channel: {e}")
        
        if "feishu" in enabled_channels:
            try:
                feishu_config = config.get("feishu", {})
                feishu = FeishuChannel(feishu_config)
                agent.register_channel("feishu", feishu)
            except ImportError as e:
                print(f"Warning: Could not load Feishu channel: {e}")
        
        if "telegram" in enabled_channels:
            try:
                telegram_config = config.get("telegram", {})
                telegram = TelegramChannel(telegram_config)
                agent.register_channel("telegram", telegram)
            except ImportError as e:
                print(f"Warning: Could not load Telegram channel: {e}")
        

        
        if not agent.channels:
            print("Error: No channels enabled!")
            sys.exit(1)
        
        # Start
        print("=" * 50)
        print("MiniClaw Starting...")
        print("=" * 50)
        print(f"Channels: {list(agent.channels.keys())}")
        print(f"Workspace: {config.get('workspace', './data')}")
        print(f"Default model: {config.get('model', 'claude-3-5-sonnet-20241022')}")
        print("=" * 50)
        
        await agent.start()
        
    except KeyboardInterrupt:
        print("\nShutting down...")
    except Exception as e:
        print(f"Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
