# NanoBot 详细设计文档

## 1. 项目概述

NanoBot 是一个基于 Python 的轻量级 AI 助手框架，核心理念是**"Ultra-Lightweight + Research-Ready"** - 极致轻量且易于研究学习。

### 1.1 核心特性
- **Python 原生实现**: 纯 Python 代码，易于阅读和修改
- **Asyncio 异步架构**: 高效的并发处理
- **消息总线设计**: 通道与 Agent 解耦
- **插件化通道**: 易于扩展新聊天平台
- **多 Provider 支持**: 20+ LLM Provider（OpenRouter、Claude、DeepSeek 等）
- **MCP 支持**: 原生集成 Model Context Protocol

---

## 2. 架构设计

### 2.1 整体架构图

```
┌──────────────────────────────────────────────────────────────────────────┐
│                           nanobot 架构                                    │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │                        CLI Layer                                  │   │
│  │  ┌──────────────┐  ┌──────────────┐  ┌────────────────────────┐  │   │
│  │  │ nanobot agent│  │nanobot gateway│  │ nanobot channels login │  │   │
│  │  └──────────────┘  └──────────────┘  └────────────────────────┘  │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│                                   │                                      │
│                                   ▼                                      │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │                      Core Services                                │   │
│  │  ┌──────────────┐  ┌──────────────┐  ┌────────────────────────┐  │   │
│  │  │  AgentLoop   │  │  MessageBus  │  │    SessionManager      │  │   │
│  │  └──────────────┘  └──────────────┘  └────────────────────────┘  │   │
│  │         │                │                      │                │   │
│  │         ▼                ▼                      ▼                │   │
│  │  ┌──────────────┐  ┌──────────────┐  ┌────────────────────────┐  │   │
│  │  │ ToolRegistry │  │LLM Provider  │  │   MemoryConsolidator   │  │   │
│  │  └──────────────┘  └──────────────┘  └────────────────────────┘  │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│                                   │                                      │
│                                   ▼                                      │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │                     Channel Layer                                 │   │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ │   │
│  │  │ Telegram │ │ Discord  │ │ WhatsApp │ │  Slack   │ │   ...    │ │   │
│  │  └──────────┘ └──────────┘ └──────────┘ └──────────┘ └──────────┘ │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│                                                                          │
└──────────────────────────────────────────────────────────────────────────┘
```

### 2.2 核心模块职责

| 模块 | 文件 | 职责 |
|------|------|------|
| CLI | `cli/commands.py` | 命令行接口，处理所有用户命令 |
| Agent Loop | `agent/loop.py` | 核心 Agent 循环，处理消息和工具调用 |
| Message Bus | `bus/queue.py` | 异步消息总线，解耦通道和 Agent |
| Session Manager | `session/manager.py` | 会话管理，历史记录持久化 |
| Tool Registry | `agent/tools/registry.py` | 工具注册和执行 |
| Provider | `providers/base.py` | LLM Provider 抽象基类 |
| Channel Manager | `channels/manager.py` | 通道生命周期管理 |
| Config | `config/schema.py` | Pydantic 配置模型 |

---

## 3. 核心代码详解

### 3.1 主入口 (nanobot/__main__.py)

```python
"""
Entry point for running nanobot as a module: python -m nanobot
"""

from nanobot.cli.commands import app

if __name__ == "__main__":
    app()  # 调用 Typer CLI 应用
```

### 3.2 CLI 层 (cli/commands.py)

```python
# ============================================================
# CLI 命令定义 - 使用 Typer 框架
# ============================================================

app = typer.Typer(
    name="nanobot",
    help=f"{__logo__} nanobot - Personal AI Assistant",
    no_args_is_help=True,
)

# ----------------------------------------------------------
# Gateway 命令 - 启动服务器模式
# ----------------------------------------------------------
@app.command()
def gateway(
    port: int | None = typer.Option(None, "--port", "-p"),
    workspace: str | None = typer.Option(None, "--workspace", "-w"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
    config: str | None = typer.Option(None, "--config", "-c"),
):
    """Start the nanobot gateway."""
    from nanobot.agent.loop import AgentLoop
    from nanobot.bus.queue import MessageBus
    from nanobot.channels.manager import ChannelManager
    from nanobot.cron.service import CronService
    from nanobot.heartbeat.service import HeartbeatService

    config = _load_runtime_config(config, workspace)
    port = port if port is not None else config.gateway.port

    # 创建核心组件
    bus = MessageBus()
    provider = _make_provider(config)
    session_manager = SessionManager(config.workspace_path)
    cron = CronService(cron_store_path)

    # 创建 Agent
    agent = AgentLoop(
        bus=bus,
        provider=provider,
        workspace=config.workspace_path,
        model=config.agents.defaults.model,
        max_iterations=config.agents.defaults.max_tool_iterations,
        context_window_tokens=config.agents.defaults.context_window_tokens,
        web_search_config=config.tools.web.search,
        cron_service=cron,
        mcp_servers=config.tools.mcp_servers,
        channels_config=config.channels,
    )

    # 设置定时任务回调
    async def on_cron_job(job: CronJob) -> str | None:
        """Execute a cron job through the agent."""
        response = await agent.process_direct(
            reminder_note,
            session_key=f"cron:{job.id}",
            channel=job.payload.channel or "cli",
            chat_id=job.payload.to or "direct",
        )
        return response
    cron.on_job = on_cron_job

    # 创建通道管理器
    channels = ChannelManager(config, bus)

    # 启动所有服务
    async def run():
        await cron.start()
        await heartbeat.start()
        await asyncio.gather(
            agent.run(),           # Agent 消息处理循环
            channels.start_all(),  # 启动所有通道
        )

    asyncio.run(run())

# ----------------------------------------------------------
# Agent 命令 - 交互式或单次消息模式
# ----------------------------------------------------------
@app.command()
def agent(
    message: str = typer.Option(None, "--message", "-m"),
    session_id: str = typer.Option("cli:direct", "--session", "-s"),
    workspace: str | None = typer.Option(None, "--workspace", "-w"),
):
    """Interact with the agent directly."""
    if message:
        # 单次消息模式
        async def run_once():
            response = await agent_loop.process_direct(message, session_id)
            _print_agent_response(response)
        asyncio.run(run_once())
    else:
        # 交互式模式
        asyncio.run(_run_interactive(agent_loop, bus, cli_channel, cli_chat_id))
```

### 3.3 消息总线 (bus/queue.py)

```python
"""Async message queue for decoupled channel-agent communication."""

import asyncio
from nanobot.bus.events import InboundMessage, OutboundMessage

class MessageBus:
    """
    Async message bus that decouples chat channels from the agent core.
    
    Channels push messages to the inbound queue, and the agent processes
    them and pushes responses to the outbound queue.
    """

    def __init__(self):
        self.inbound: asyncio.Queue[InboundMessage] = asyncio.Queue()
        self.outbound: asyncio.Queue[OutboundMessage] = asyncio.Queue()

    async def publish_inbound(self, msg: InboundMessage) -> None:
        """Publish a message from a channel to the agent."""
        await self.inbound.put(msg)

    async def consume_inbound(self) -> InboundMessage:
        """Consume the next inbound message (blocks until available)."""
        return await self.inbound.get()

    async def publish_outbound(self, msg: OutboundMessage) -> None:
        """Publish a response from the agent to channels."""
        await self.outbound.put(msg)

    async def consume_outbound(self) -> OutboundMessage:
        """Consume the next outbound message (blocks until available)."""
        return await self.outbound.get()

    @property
    def inbound_size(self) -> int:
        """Number of pending inbound messages."""
        return self.inbound.qsize()

    @property
    def outbound_size(self) -> int:
        """Number of pending outbound messages."""
        return self.outbound.qsize()
```

### 3.4 Agent 循环 (agent/loop.py)

```python
"""Agent loop: the core processing engine."""

class AgentLoop:
    """
    The agent loop is the core processing engine.

    It:
    1. Receives messages from the bus
    2. Builds context with history, memory, skills
    3. Calls the LLM
    4. Executes tool calls
    5. Sends responses back
    """

    _TOOL_RESULT_MAX_CHARS = 16_000  # 工具结果最大长度限制

    def __init__(
        self,
        bus: MessageBus,
        provider: LLMProvider,
        workspace: Path,
        model: str | None = None,
        max_iterations: int = 40,
        context_window_tokens: int = 65_536,
        web_search_config: WebSearchConfig | None = None,
        cron_service: CronService | None = None,
        mcp_servers: dict | None = None,
        channels_config: ChannelsConfig | None = None,
    ):
        self.bus = bus
        self.provider = provider
        self.workspace = workspace
        self.model = model or provider.get_default_model()
        self.max_iterations = max_iterations
        self.context_window_tokens = context_window_tokens
        
        # 核心组件
        self.context = ContextBuilder(workspace)
        self.sessions = SessionManager(workspace)
        self.tools = ToolRegistry()
        self.subagents = SubagentManager(...)
        self.memory_consolidator = MemoryConsolidator(...)
        
        self._register_default_tools()

    def _register_default_tools(self) -> None:
        """Register the default set of tools."""
        allowed_dir = self.workspace if self.restrict_to_workspace else None
        
        # 文件操作工具
        self.tools.register(ReadFileTool(workspace=self.workspace, allowed_dir=allowed_dir))
        self.tools.register(WriteFileTool(workspace=self.workspace, allowed_dir=allowed_dir))
        self.tools.register(EditFileTool(workspace=self.workspace, allowed_dir=allowed_dir))
        self.tools.register(ListDirTool(workspace=self.workspace, allowed_dir=allowed_dir))
        
        # 执行和搜索工具
        self.tools.register(ExecTool(working_dir=str(self.workspace), ...))
        self.tools.register(WebSearchTool(config=self.web_search_config, proxy=self.web_proxy))
        self.tools.register(WebFetchTool(proxy=self.web_proxy))
        
        # 通信和调度工具
        self.tools.register(MessageTool(send_callback=self.bus.publish_outbound))
        self.tools.register(SpawnTool(manager=self.subagents))
        if self.cron_service:
            self.tools.register(CronTool(self.cron_service))

    # ----------------------------------------------------------
    # 主运行循环
    # ----------------------------------------------------------
    async def run(self) -> None:
        """Run the agent loop, dispatching messages as tasks."""
        self._running = True
        await self._connect_mcp()  # 连接 MCP 服务器
        
        while self._running:
            try:
                # 从总线获取消息（带超时以便检查停止信号）
                msg = await asyncio.wait_for(self.bus.consume_inbound(), timeout=1.0)
            except asyncio.TimeoutError:
                continue
            
            # 处理特殊命令
            cmd = msg.content.strip().lower()
            if cmd == "/stop":
                await self._handle_stop(msg)
            elif cmd == "/restart":
                await self._handle_restart(msg)
            else:
                # 创建任务处理消息
                task = asyncio.create_task(self._dispatch(msg))
                self._active_tasks.setdefault(msg.session_key, []).append(task)

    # ----------------------------------------------------------
    # 单条消息处理
    # ----------------------------------------------------------
    async def _process_message(
        self,
        msg: InboundMessage,
        session_key: str | None = None,
        on_progress: Callable[[str], Awaitable[None]] | None = None,
    ) -> OutboundMessage | None:
        """Process a single inbound message and return the response."""
        
        key = session_key or msg.session_key
        session = self.sessions.get_or_create(key)
        
        # 处理特殊命令
        cmd = msg.content.strip().lower()
        if cmd == "/new":
            # 归档并清空会话
            await self.memory_consolidator.archive_unconsolidated(session)
            session.clear()
            self.sessions.save(session)
            return OutboundMessage(channel=msg.channel, chat_id=msg.chat_id,
                                  content="New session started.")
        
        if cmd == "/help":
            return OutboundMessage(channel=msg.channel, chat_id=msg.chat_id,
                                  content="🐈 nanobot commands: /new, /stop, /restart, /help")
        
        # 可能触发记忆整合
        await self.memory_consolidator.maybe_consolidate_by_tokens(session)
        
        # 设置工具上下文
        self._set_tool_context(msg.channel, msg.chat_id, msg.metadata.get("message_id"))
        
        # 构建消息上下文
        history = session.get_history(max_messages=0)  # 获取未整合的历史
        initial_messages = self.context.build_messages(
            history=history,
            current_message=msg.content,
            media=msg.media if msg.media else None,
            channel=msg.channel, chat_id=msg.chat_id,
        )
        
        # 运行 Agent 迭代循环
        final_content, _, all_msgs = await self._run_agent_loop(
            initial_messages, on_progress=on_progress or _bus_progress
        )
        
        # 保存对话历史
        self._save_turn(session, all_msgs, 1 + len(history))
        self.sessions.save(session)
        await self.memory_consolidator.maybe_consolidate_by_tokens(session)
        
        return OutboundMessage(
            channel=msg.channel, chat_id=msg.chat_id, content=final_content
        )

    # ----------------------------------------------------------
    # Agent 迭代循环（LLM 调用 + 工具执行）
    # ----------------------------------------------------------
    async def _run_agent_loop(
        self,
        initial_messages: list[dict],
        on_progress: Callable[..., Awaitable[None]] | None = None,
    ) -> tuple[str | None, list[str], list[dict]]:
        """Run the agent iteration loop."""
        messages = initial_messages
        iteration = 0
        final_content = None
        tools_used: list[str] = []

        while iteration < self.max_iterations:
            iteration += 1
            
            # 获取工具定义
            tool_defs = self.tools.get_definitions()
            
            # 调用 LLM
            response = await self.provider.chat_with_retry(
                messages=messages,
                tools=tool_defs,
                model=self.model,
            )
            
            if response.has_tool_calls:
                # 有工具调用 - 执行工具
                if on_progress:
                    await on_progress(self._tool_hint(response.tool_calls), tool_hint=True)
                
                # 添加助手消息（含 tool_calls）
                messages = self.context.add_assistant_message(
                    messages, response.content, 
                    [tc.to_openai_tool_call() for tc in response.tool_calls]
                )
                
                # 执行每个工具调用
                for tool_call in response.tool_calls:
                    tools_used.append(tool_call.name)
                    result = await self.tools.execute(tool_call.name, tool_call.arguments)
                    messages = self.context.add_tool_result(
                        messages, tool_call.id, tool_call.name, result
                    )
            else:
                # 没有工具调用 - 返回最终答案
                clean = self._strip_think(response.content)
                messages = self.context.add_assistant_message(messages, clean)
                final_content = clean
                break
        
        return final_content, tools_used, messages
```

### 3.5 Provider 抽象 (providers/base.py)

```python
"""Base LLM provider interface."""

@dataclass
class ToolCallRequest:
    """A tool call request from the LLM."""
    id: str
    name: str
    arguments: dict[str, Any]
    provider_specific_fields: dict[str, Any] | None = None

    def to_openai_tool_call(self) -> dict[str, Any]:
        """Serialize to an OpenAI-style tool_call payload."""
        return {
            "id": self.id,
            "type": "function",
            "function": {
                "name": self.name,
                "arguments": json.dumps(self.arguments, ensure_ascii=False),
            },
        }


@dataclass
class LLMResponse:
    """Response from an LLM provider."""
    content: str | None
    tool_calls: list[ToolCallRequest] = field(default_factory=list)
    finish_reason: str = "stop"
    usage: dict[str, int] = field(default_factory=dict)
    reasoning_content: str | None = None  # Kimi, DeepSeek-R1 等
    thinking_blocks: list[dict] | None = None  # Anthropic extended thinking
    
    @property
    def has_tool_calls(self) -> bool:
        return len(self.tool_calls) > 0


class LLMProvider(ABC):
    """Abstract base class for LLM providers."""

    _CHAT_RETRY_DELAYS = (1, 2, 4)  # 重试延迟（秒）
    _TRANSIENT_ERROR_MARKERS = (
        "429", "rate limit", "500", "502", "503", "504",
        "overloaded", "timeout", "timed out", "connection",
    )

    def __init__(self, api_key: str | None = None, api_base: str | None = None):
        self.api_key = api_key
        self.api_base = api_base
        self.generation: GenerationSettings = GenerationSettings()

    @abstractmethod
    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        model: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
    ) -> LLMResponse:
        """Send a chat completion request."""
        pass

    # ----------------------------------------------------------
    # 带重试的聊天调用
    # ----------------------------------------------------------
    async def chat_with_retry(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        model: str | None = None,
        max_tokens: object = _SENTINEL,
        temperature: object = _SENTINEL,
    ) -> LLMResponse:
        """Call chat() with retry on transient provider failures."""
        # 使用 self.generation 中的默认值
        if max_tokens is self._SENTINEL:
            max_tokens = self.generation.max_tokens
        if temperature is self._SENTINEL:
            temperature = self.generation.temperature

        kw = dict(
            messages=messages, tools=tools, model=model,
            max_tokens=max_tokens, temperature=temperature,
        )

        for attempt, delay in enumerate(self._CHAT_RETRY_DELAYS, start=1):
            response = await self._safe_chat(**kw)
            
            if response.finish_reason != "error":
                return response
            
            # 检查是否是暂时性错误
            if not self._is_transient_error(response.content):
                # 检查是否是图片不支持错误
                if self._is_image_unsupported_error(response.content):
                    stripped = self._strip_image_content(messages)
                    if stripped is not None:
                        return await self._safe_chat(**{**kw, "messages": stripped})
                return response
            
            logger.warning("LLM transient error (attempt {}/{}), retrying in {}s", 
                          attempt, len(self._CHAT_RETRY_DELAYS), delay)
            await asyncio.sleep(delay)

        return await self._safe_chat(**kw)
```

### 3.6 会话管理 (session/manager.py)

```python
"""Session management for conversation history."""

@dataclass
class Session:
    """
    A conversation session.
    
    Stores messages in JSONL format for easy reading and persistence.
    Messages are append-only for LLM cache efficiency.
    """

    key: str  # channel:chat_id
    messages: list[dict[str, Any]] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    metadata: dict[str, Any] = field(default_factory=dict)
    last_consolidated: int = 0  # 已整合到文件的消息数

    def add_message(self, role: str, content: str, **kwargs: Any) -> None:
        """Add a message to the session."""
        msg = {
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
            **kwargs
        }
        self.messages.append(msg)
        self.updated_at = datetime.now()

    def get_history(self, max_messages: int = 500) -> list[dict[str, Any]]:
        """Return unconsolidated messages for LLM input."""
        unconsolidated = self.messages[self.last_consolidated:]
        sliced = unconsolidated[-max_messages:]
        
        # 移除开头的非用户消息，避免孤立的 tool_result
        for i, m in enumerate(sliced):
            if m.get("role") == "user":
                sliced = sliced[i:]
                break
        
        # 转换为 LLM 格式
        out: list[dict[str, Any]] = []
        for m in sliced:
            entry: dict[str, Any] = {"role": m["role"], "content": m.get("content", "")}
            for k in ("tool_calls", "tool_call_id", "name"):
                if k in m:
                    entry[k] = m[k]
            out.append(entry)
        return out

    def clear(self) -> None:
        """Clear all messages and reset session."""
        self.messages = []
        self.last_consolidated = 0
        self.updated_at = datetime.now()


class SessionManager:
    """Manages conversation sessions."""

    def __init__(self, workspace: Path):
        self.workspace = workspace
        self.sessions_dir = ensure_dir(self.workspace / "sessions")
        self._cache: dict[str, Session] = {}

    def get_or_create(self, key: str) -> Session:
        """Get an existing session or create a new one."""
        if key in self._cache:
            return self._cache[key]
        
        session = self._load(key)
        if session is None:
            session = Session(key=key)
        
        self._cache[key] = session
        return session

    def _load(self, key: str) -> Session | None:
        """Load a session from disk (JSONL format)."""
        path = self._get_session_path(key)
        if not path.exists():
            return None
        
        try:
            messages = []
            metadata = {}
            created_at = None
            last_consolidated = 0
            
            with open(path, encoding="utf-8") as f:
                for line in f:
                    data = json.loads(line.strip())
                    
                    if data.get("_type") == "metadata":
                        metadata = data.get("metadata", {})
                        created_at = datetime.fromisoformat(data["created_at"]) if data.get("created_at") else None
                        last_consolidated = data.get("last_consolidated", 0)
                    else:
                        messages.append(data)
            
            return Session(
                key=key,
                messages=messages,
                created_at=created_at or datetime.now(),
                metadata=metadata,
                last_consolidated=last_consolidated
            )
        except Exception as e:
            logger.warning("Failed to load session {}: {}", key, e)
            return None

    def save(self, session: Session) -> None:
        """Save a session to disk (JSONL format)."""
        path = self._get_session_path(session.key)
        
        with open(path, "w", encoding="utf-8") as f:
            # 写入元数据行
            metadata_line = {
                "_type": "metadata",
                "key": session.key,
                "created_at": session.created_at.isoformat(),
                "updated_at": session.updated_at.isoformat(),
                "metadata": session.metadata,
                "last_consolidated": session.last_consolidated
            }
            f.write(json.dumps(metadata_line, ensure_ascii=False) + "\n")
            
            # 写入消息行
            for msg in session.messages:
                f.write(json.dumps(msg, ensure_ascii=False) + "\n")
        
        self._cache[session.key] = session
```

### 3.7 工具注册表 (agent/tools/registry.py)

```python
"""Tool registry for dynamic tool management."""

class ToolRegistry:
    """
    Registry for agent tools.
    
    Allows dynamic registration and execution of tools.
    """

    def __init__(self):
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        """Register a tool."""
        self._tools[tool.name] = tool

    def unregister(self, name: str) -> None:
        """Unregister a tool by name."""
        self._tools.pop(name, None)

    def get(self, name: str) -> Tool | None:
        """Get a tool by name."""
        return self._tools.get(name)

    def has(self, name: str) -> bool:
        """Check if a tool is registered."""
        return name in self._tools

    def get_definitions(self) -> list[dict[str, Any]]:
        """Get all tool definitions in OpenAI format."""
        return [tool.to_schema() for tool in self._tools.values()]

    async def execute(self, name: str, params: dict[str, Any]) -> str:
        """Execute a tool by name with given parameters."""
        _HINT = "\n\n[Analyze the error above and try a different approach.]"
        
        tool = self._tools.get(name)
        if not tool:
            return f"Error: Tool '{name}' not found. Available: {', '.join(self.tool_names)}"
        
        try:
            # 参数类型转换
            params = tool.cast_params(params)
            
            # 参数验证
            errors = tool.validate_params(params)
            if errors:
                return f"Error: Invalid parameters for tool '{name}': " + "; ".join(errors) + _HINT
            
            # 执行工具
            result = await tool.execute(**params)
            if isinstance(result, str) and result.startswith("Error"):
                return result + _HINT
            return result
        except Exception as e:
            return f"Error executing {name}: {str(e)}" + _HINT

    @property
    def tool_names(self) -> list[str]:
        return list(self._tools.keys())
```

### 3.8 配置系统 (config/schema.py)

```python
"""Configuration schema using Pydantic."""

class Base(BaseModel):
    """Base model that accepts both camelCase and snake_case keys."""
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class AgentDefaults(Base):
    """Default agent configuration."""
    
    workspace: str = "~/.nanobot/workspace"
    model: str = "anthropic/claude-opus-4-5"
    provider: str = "auto"  # 自动检测 Provider
    max_tokens: int = 8192
    context_window_tokens: int = 65_536  # 上下文窗口大小
    temperature: float = 0.1
    max_tool_iterations: int = 40
    reasoning_effort: str | None = None  # low / medium / high


class ProvidersConfig(Base):
    """Configuration for LLM providers."""
    
    custom: ProviderConfig = Field(default_factory=ProviderConfig)
    azure_openai: ProviderConfig = Field(default_factory=ProviderConfig)
    anthropic: ProviderConfig = Field(default_factory=ProviderConfig)
    openai: ProviderConfig = Field(default_factory=ProviderConfig)
    openrouter: ProviderConfig = Field(default_factory=ProviderConfig)
    deepseek: ProviderConfig = Field(default_factory=ProviderConfig)
    groq: ProviderConfig = Field(default_factory=ProviderConfig)
    # ... 20+ providers


class Config(BaseSettings):
    """Root configuration for nanobot."""
    
    agents: AgentsConfig = Field(default_factory=AgentsConfig)
    channels: ChannelsConfig = Field(default_factory=ChannelsConfig)
    providers: ProvidersConfig = Field(default_factory=ProvidersConfig)
    gateway: GatewayConfig = Field(default_factory=GatewayConfig)
    tools: ToolsConfig = Field(default_factory=ToolsConfig)

    def _match_provider(self, model: str | None = None) -> tuple[ProviderConfig | None, str | None]:
        """Match provider config and its registry name."""
        forced = self.agents.defaults.provider
        if forced != "auto":
            p = getattr(self.providers, forced, None)
            return (p, forced) if p else (None, None)
        
        model_lower = (model or self.agents.defaults.model).lower()
        model_prefix = model_lower.split("/", 1)[0] if "/" in model_lower else ""
        
        # 1. 显式 Provider 前缀优先
        for spec in PROVIDERS:
            p = getattr(self.providers, spec.name, None)
            if p and model_prefix and model_prefix.replace("-", "_") == spec.name:
                if spec.is_oauth or spec.is_local or p.api_key:
                    return p, spec.name
        
        # 2. 按关键字匹配
        for spec in PROVIDERS:
            p = getattr(self.providers, spec.name, None)
            if p and any(kw in model_lower for kw in spec.keywords):
                if spec.is_oauth or spec.is_local or p.api_key:
                    return p, spec.name
        
        # 3. 本地 Provider 回退
        for spec in PROVIDERS:
            if spec.is_local:
                p = getattr(self.providers, spec.name, None)
                if p and p.api_base:
                    return p, spec.name
        
        # 4. 第一个有 API key 的 Provider
        for spec in PROVIDERS:
            p = getattr(self.providers, spec.name, None)
            if p and p.api_key:
                return p, spec.name
        
        return None, None
```

---

## 4. 设计理念

### 4.1 "Ultra-Lightweight"
- 核心代码约 5000 行 Python
- 最小化依赖，快速启动
- 单一进程异步架构

### 4.2 "Research-Ready"
- 代码清晰易读，适合学习研究
- 模块化设计，易于扩展
- 完善的类型注解

### 4.3 "Plugin Architecture"
- 通道插件系统：易于添加新聊天平台
- Provider 插件系统：易于添加新 LLM Provider
- MCP 支持：集成外部工具生态

### 4.4 "Production-Ready"
- 完善的错误处理和重试机制
- 会话持久化和记忆整合
- 心跳服务和定时任务

---

## 5. 技术栈

| 组件 | 技术 | 用途 |
|------|------|------|
| 运行时 | Python 3.11+ | 主进程 |
| 异步框架 | Asyncio | 并发处理 |
| CLI | Typer | 命令行接口 |
| 配置 | Pydantic | 配置验证 |
| 数据库 | 文件 (JSONL) | 会话存储 |
| LLM SDK | LiteLLM / 自定义 | 多 Provider 支持 |
| 日志 | Loguru | 结构化日志 |

---

## 6. 代码统计

```
Language    Files    Lines    Code    Comments    Blanks
Python        65    ~15000   ~12000      ~1500      ~1500
```

核心逻辑约 12000 行代码。
