# MiniClaw 设计方案

> **设计理念**: 取 NanoClaw 的简洁和 NanoBot 的 Python 生态，打造一个真正极简、易学习、易扩展的 AI Agent 框架。

---

## 1. 核心设计原则

### 1.1 KISS (Keep It Stupidly Simple)
- 核心代码不超过 3000 行
- 单一文件架构（一个文件实现核心功能）
- 无复杂抽象，代码即文档

### 1.2 渐进式复杂度
```
Level 1: 单文件脚本（100 行）- 跑起来再说
Level 2: 模块化结构（1000 行）- 添加通道和工具
Level 3: 完整框架（3000 行）- 生产环境使用
```

### 1.3 显式优于隐式
- 配置全部在代码中（像 NanoClaw）
- 但提供清晰的配置结构（像 NanoBot）
- 不使用魔术，一切都可追踪

---

## 2. 架构设计

### 2.1 整体架构

```
┌─────────────────────────────────────────────────────────────┐
│                      MiniClaw Architecture                   │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌──────────────────────────────────────────────────────┐  │
│  │                    Core (Single File)                 │  │
│  │  ┌────────────┐  ┌────────────┐  ┌────────────────┐  │  │
│  │  │   Agent    │  │   Tools    │  │    Memory      │  │  │
│  │  │   Loop     │  │  Registry  │  │   Manager      │  │  │
│  │  └────────────┘  └────────────┘  └────────────────┘  │  │
│  └──────────────────────────────────────────────────────┘  │
│                         │                                    │
│  ┌──────────────────────┼────────────────────────────────┐  │
│  │                   Channels                            │  │
│  │  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────────────┐  │  │
│  │  │  CLI   │ │Discord │ │Telegram│ │  (Extensible)  │  │  │
│  │  └────────┘ └────────┘ └────────┘ └────────────────┘  │  │
│  └───────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌───────────────────────────────────────────────────────┐  │
│  │                   Storage (JSONL)                      │  │
│  │  sessions.jsonl  |  memory.md  |  tasks.json          │  │
│  └───────────────────────────────────────────────────────┘  │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 文件结构

```
miniclaw/
├── miniclaw.py          # 核心（单文件，~2000 行）
├── channels/
│   ├── __init__.py
│   ├── cli.py           # 命令行交互
│   ├── discord.py       # Discord 通道
│   └── telegram.py      # Telegram 通道
├── tools/
│   ├── __init__.py
│   ├── fs.py            # 文件操作
│   ├── exec.py          # 执行命令
│   └── web.py           # 网络搜索
├── memory/
│   ├── __init__.py
│   └── manager.py       # 记忆管理
├── config.py            # 配置（代码即配置）
├── main.py              # 入口
└── README.md
```

---

## 3. 核心代码设计

### 3.1 极简核心 (miniclaw.py)

```python
#!/usr/bin/env python3
"""
MiniClaw - A minimal AI agent framework

核心理念: 一个文件，理解全部。
"""

import asyncio
import json
import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, AsyncIterator, Callable

# ============================================================
# 配置（代码即配置，修改这里即可）
# ============================================================

class Config:
    """All configuration in one place. Edit this file to customize."""
    
    # LLM 配置
    LLM_MODEL = os.getenv("MINICLAW_MODEL", "claude-3-5-sonnet-20241022")
    LLM_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
    LLM_BASE_URL = os.getenv("ANTHROPIC_BASE_URL", "https://api.anthropic.com")
    
    # 行为配置
    MAX_ITERATIONS = 20           # 最大工具调用次数
    CONTEXT_WINDOW = 8000         # 上下文窗口大小
    TEMPERATURE = 0.7
    
    # 路径配置
    WORKSPACE = Path(os.getenv("MINICLAW_WORKSPACE", "~/.miniclaw")).expanduser()
    MEMORY_FILE = WORKSPACE / "memory.md"
    SESSIONS_DIR = WORKSPACE / "sessions"
    
    # 通道配置（启用哪些通道）
    CHANNELS = ["cli"]  # 默认只启用 CLI，可添加 "discord", "telegram"


# ============================================================
# 数据模型
# ============================================================

@dataclass
class Message:
    """A message in the conversation."""
    role: str  # "user", "assistant", "tool"
    content: str
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: dict = field(default_factory=dict)


@dataclass  
class Session:
    """A conversation session."""
    id: str  # channel:user_id
    messages: list[Message] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    
    def add(self, role: str, content: str, **metadata) -> None:
        self.messages.append(Message(role=role, content=content, metadata=metadata))
    
    def get_context(self, max_tokens: int = 8000) -> list[dict]:
        """Get messages for LLM context, respecting token limit."""
        # 简单策略：取最近的消息
        result = []
        total = 0
        for msg in reversed(self.messages):
            # 粗略估计：1 token ≈ 4 chars
            tokens = len(msg.content) // 4
            if total + tokens > max_tokens:
                break
            result.insert(0, {"role": msg.role, "content": msg.content})
            total += tokens
        return result


# ============================================================
# 工具系统
# ============================================================

class Tool:
    """Base class for tools."""
    name: str = ""
    description: str = ""
    parameters: dict = field(default_factory=dict)
    
    async def run(self, **kwargs) -> str:
        raise NotImplementedError
    
    def to_schema(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": {
                "type": "object",
                "properties": self.parameters,
                "required": list(self.parameters.keys()),
            }
        }


class ReadFile(Tool):
    """Read a file from the workspace."""
    name = "read_file"
    description = "Read the contents of a file"
    parameters = {
        "path": {"type": "string", "description": "Relative path to the file"}
    }
    
    async def run(self, path: str) -> str:
        full_path = Config.WORKSPACE / path
        # 安全检查：确保在 workspace 内
        if not str(full_path.resolve()).startswith(str(Config.WORKSPACE.resolve())):
            return "Error: Path outside workspace"
        try:
            return full_path.read_text()
        except Exception as e:
            return f"Error: {e}"


class ListDir(Tool):
    """List directory contents."""
    name = "list_dir"
    description = "List files in a directory"
    parameters = {
        "path": {"type": "string", "description": "Relative path to directory"}
    }
    
    async def run(self, path: str = ".") -> str:
        full_path = Config.WORKSPACE / path
        try:
            files = os.listdir(full_path)
            return "\n".join(files)
        except Exception as e:
            return f"Error: {e}"


class ToolRegistry:
    """Simple tool registry."""
    
    def __init__(self):
        self._tools: dict[str, Tool] = {}
        self.register(ReadFile())
        self.register(ListDir())
    
    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool
    
    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)
    
    def list(self) -> list[dict]:
        return [t.to_schema() for t in self._tools.values()]


# ============================================================
# 记忆系统
# ============================================================

class MemoryManager:
    """Simple file-based memory."""
    
    def __init__(self):
        Config.WORKSPACE.mkdir(parents=True, exist_ok=True)
        Config.MEMORY_FILE.touch(exist_ok=True)
    
    def read(self) -> str:
        """Read the memory file."""
        return Config.MEMORY_FILE.read_text()
    
    def append(self, content: str) -> None:
        """Append to memory."""
        with open(Config.MEMORY_FILE, "a") as f:
            f.write(f"\n## {datetime.now().isoformat()}\n")
            f.write(content)
    
    def get_context(self) -> str:
        """Get memory as context for LLM."""
        memory = self.read()
        if memory:
            return f"<memory>\n{memory}\n</memory>\n\n"
        return ""


# ============================================================
# LLM 客户端
# ============================================================

class LLMClient:
    """Simple LLM client."""
    
    def __init__(self):
        self.api_key = Config.LLM_API_KEY
        self.base_url = Config.LLM_BASE_URL
        self.model = Config.LLM_MODEL
    
    async def chat(
        self,
        messages: list[dict],
        tools: list[dict] | None = None
    ) -> dict:
        """Call LLM API."""
        import httpx
        
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        
        body = {
            "model": self.model,
            "messages": messages,
            "max_tokens": 4096,
            "temperature": Config.TEMPERATURE,
        }
        
        if tools:
            body["tools"] = tools
        
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.base_url}/v1/messages",
                headers=headers,
                json=body,
                timeout=60
            )
            resp.raise_for_status()
            return resp.json()


# ============================================================
# Agent 核心
# ============================================================

class Agent:
    """The main agent loop."""
    
    def __init__(self):
        self.llm = LLMClient()
        self.tools = ToolRegistry()
        self.memory = MemoryManager()
        self.sessions: dict[str, Session] = {}
    
    def get_session(self, session_id: str) -> Session:
        """Get or create a session."""
        if session_id not in self.sessions:
            self.sessions[session_id] = Session(id=session_id)
        return self.sessions[session_id]
    
    async def process(
        self,
        session_id: str,
        message: str
    ) -> AsyncIterator[str]:
        """
        Process a message and yield responses.
        
        Yields:
            Text chunks or tool call descriptions
        """
        session = self.get_session(session_id)
        
        # 添加用户消息
        session.add("user", message)
        
        # 构建上下文
        context = self.memory.get_context()
        messages = [
            {"role": "user", "content": context + message}
        ]
        
        # Agent 循环
        for iteration in range(Config.MAX_ITERATIONS):
            # 调用 LLM
            response = await self.llm.chat(
                messages=messages,
                tools=self.tools.list()
            )
            
            content = response.get("content", [])
            
            # 处理响应
            for block in content:
                if block["type"] == "text":
                    text = block["text"]
                    session.add("assistant", text)
                    yield text
                    return  # 有文本响应就结束
                
                elif block["type"] == "tool_use":
                    tool_name = block["name"]
                    tool_input = block["input"]
                    
                    yield f"[Using tool: {tool_name}]"
                    
                    # 执行工具
                    tool = self.tools.get(tool_name)
                    if tool:
                        result = await tool.run(**tool_input)
                    else:
                        result = f"Error: Tool {tool_name} not found"
                    
                    # 添加工具结果到上下文
                    messages.append({
                        "role": "user",
                        "content": f"Tool {tool_name} result: {result}"
                    })
                    
                    yield f"\n[Result: {result[:200]}...]"
        
        yield "[Max iterations reached]"


# ============================================================
# 通道基类
# ============================================================

class Channel:
    """Base class for channels."""
    
    name: str = ""
    
    async def start(self, agent: Agent, on_message: Callable) -> None:
        """Start the channel."""
        raise NotImplementedError
    
    async def stop(self) -> None:
        """Stop the channel."""
        pass


# ============================================================
# 主入口
# ============================================================

async def main():
    """Main entry point."""
    agent = Agent()
    
    # 加载启用的通道
    channels = []
    for name in Config.CHANNELS:
        if name == "cli":
            from channels.cli import CLIChannel
            channels.append(CLIChannel())
        elif name == "discord":
            from channels.discord import DiscordChannel
            channels.append(DiscordChannel())
    
    # 启动所有通道
    await asyncio.gather(*[
        ch.start(agent, agent.process) for ch in channels
    ])


if __name__ == "__main__":
    asyncio.run(main())
```

### 3.2 CLI 通道 (channels/cli.py)

```python
"""CLI channel for interactive use."""

import asyncio
from prompt_toolkit import PromptSession
from prompt_toolkit.patch_stdout import patch_stdout
from rich.console import Console
from rich.markdown import Markdown

console = Console()


class CLIChannel:
    """Command-line interface channel."""
    
    name = "cli"
    
    def __init__(self):
        self.session = PromptSession()
        self.running = False
    
    async def start(self, agent, on_message):
        """Start interactive CLI."""
        self.running = True
        console.print("[bold green]MiniClaw[/bold green] ready! Type 'exit' to quit.\n")
        
        while self.running:
            try:
                with patch_stdout():
                    user_input = await self.session.prompt_async("You: ")
                
                if user_input.lower() in ("exit", "quit"):
                    break
                
                # Process message
                console.print("\n[dim]Thinking...[/dim]\n")
                response = ""
                async for chunk in on_message("cli:user", user_input):
                    response += chunk
                    console.print(chunk, end="")
                
                console.print()  # New line
                
            except (EOFError, KeyboardInterrupt):
                break
        
        console.print("\n[dim]Goodbye![/dim]")
```

### 3.3 配置示例 (config.py)

```python
"""
MiniClaw Configuration

Edit this file to customize MiniClaw.
"""

import os
from pathlib import Path

class Config:
    # ========================================
    # LLM Configuration
    # ========================================
    
    # Provider: "anthropic", "openai", "openrouter"
    LLM_PROVIDER = os.getenv("MINICLAW_PROVIDER", "anthropic")
    
    # Model name
    LLM_MODEL = os.getenv("MINICLAW_MODEL", "claude-3-5-sonnet-20241022")
    
    # API Key
    LLM_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
    
    # Base URL (for proxy or local models)
    LLM_BASE_URL = os.getenv("ANTHROPIC_BASE_URL", "https://api.anthropic.com")
    
    # ========================================
    # Behavior Settings
    # ========================================
    
    MAX_ITERATIONS = 20      # Max tool calls per turn
    CONTEXT_WINDOW = 8000    # Token limit for context
    TEMPERATURE = 0.7
    
    # ========================================
    # Paths
    # ========================================
    
    WORKSPACE = Path(os.getenv("MINICLAW_WORKSPACE", "~/.miniclaw")).expanduser()
    
    # ========================================
    # Channels
    # ========================================
    
    CHANNELS = ["cli"]  # Add "discord", "telegram" as needed
    
    # Discord config (only needed if using discord channel)
    DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "")
    DISCORD_ALLOWED_USERS = []  # Empty = allow all
    
    # Telegram config (only needed if using telegram channel)
    TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
    TELEGRAM_ALLOWED_USERS = []


# Validate configuration
def validate():
    assert Config.LLM_API_KEY, "LLM_API_KEY is required"
    assert Config.WORKSPACE.exists() or Config.WORKSPACE.parent.exists(), \
        f"Cannot create workspace at {Config.WORKSPACE}"
```

---

## 4. 关键设计决策

### 4.1 为什么选择单文件核心？

```
优点:
✅ 新用户可以一行命令体验: curl ... | python
✅ 无需理解复杂的文件结构
✅ 便于分发和部署
✅ 减少 import 开销

如何保持可维护性:
- 使用清晰的类组织
- 每个类一个明确的职责
- 注释说明各个部分的作用
```

### 4.2 为什么使用 JSONL 而不是数据库？

```
优点:
✅ 人类可读，易于调试
✅ 无需依赖（SQLite 需要编译）
✅ 易于备份和版本控制
✅ 可以用 grep/cat 等工具查看

权衡:
- 查询性能差（对小型应用不是问题）
- 并发写入需要文件锁
```

### 4.3 为什么不使用容器隔离？

```
理由:
1. 增加复杂度（需要 Docker）
2. 启动延迟（秒级）
3. 对于学习项目不必要

替代方案:
- 使用文件系统权限限制
- 提供可选的沙盒模式（未来）
```

---

## 5. 扩展指南

### 5.1 添加新工具

```python
# tools/my_tool.py
from miniclaw import Tool

class MyTool(Tool):
    name = "my_tool"
    description = "Does something cool"
    parameters = {
        "input": {"type": "string", "description": "Input to process"}
    }
    
    async def run(self, input: str) -> str:
        return f"Processed: {input}"

# 在 miniclaw.py 中注册
self.tools.register(MyTool())
```

### 5.2 添加新通道

```python
# channels/my_channel.py
from miniclaw import Channel

class MyChannel(Channel):
    name = "my_channel"
    
    async def start(self, agent, on_message):
        # 连接到平台
        # 当收到消息时调用 on_message(session_id, message)
        pass
```

### 5.3 添加新 LLM Provider

```python
# 修改 LLMClient 类
async def chat(self, messages, tools=None):
    if Config.LLM_PROVIDER == "anthropic":
        return await self._call_anthropic(messages, tools)
    elif Config.LLM_PROVIDER == "openai":
        return await self._call_openai(messages, tools)
    # ...
```

---

## 6. 代码统计目标

```
miniclaw.py     ~2000 lines  (核心)
channels/       ~500 lines   (CLI + 1-2 示例通道)
tools/          ~300 lines   (文件、执行、搜索)
memory/         ~200 lines   (记忆管理)
config.py       ~50 lines    (配置)
────────────────────────────
Total           ~3000 lines
```

---

## 7. 使用示例

### 7.1 快速开始

```bash
# 1. 克隆仓库
git clone https://github.com/user/miniclaw.git
cd miniclaw

# 2. 安装依赖（可选，纯标准库）
pip install prompt_toolkit rich httpx

# 3. 配置
export ANTHROPIC_API_KEY=your_key

# 4. 运行
python miniclaw.py
```

### 7.2 交互示例

```
MiniClaw ready! Type 'exit' to quit.

You: Read the README file
[Using tool: read_file]
[Result: # MiniClaw...]

MiniClaw: I've read the README. This is a minimal AI agent framework...

You: Remember that I prefer Python
[Memory updated]

You: What language do I prefer?
MiniClaw: You prefer Python (from your memory).
```

---

## 8. 与 NanoClaw/NanoBot 的对比

| 特性 | NanoClaw | NanoBot | MiniClaw (本设计) |
|------|----------|---------|-------------------|
| 代码量 | ~6,000 | ~12,000 | ~3,000 |
| 语言 | TypeScript | Python | Python |
| 容器隔离 | ✅ | ❌ | ❌ |
| 多 Provider | ❌ | ✅ (20+) | ✅ (3-5) |
| 通道数量 | 5+ | 10+ | 2-3 |
| 配置方式 | 代码 | JSON | 代码 |
| 数据库 | SQLite | JSONL | JSONL |
| 学习曲线 | 中 | 较高 | 低 |
| 生产就绪 | ✅ | ✅ | 实验性 |

---

## 9. 设计理念总结

1. **极简**: 3000 行代码，一个文件理解全部
2. **显式**: 无魔术，一切都可追踪
3. **可扩展**: 清晰的接口，易于添加功能
4. **教育**: 代码即教程，注释即文档
5. **实用**: 虽然是学习项目，但真的能用

---

## 10. 后续可能添加的功能（保持简洁）

- [ ] 更多 LLM Provider (OpenAI, OpenRouter)
- [ ] 更多通道 (Slack, WhatsApp)
- [ ] 定时任务（简化版）
- [ ] 记忆自动总结
- [ ] 可选的 Docker 沙盒

> 注意：每个新功能都要评估是否增加过多复杂度。
