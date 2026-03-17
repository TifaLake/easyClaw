# MiniClaw API Documentation

MiniClaw 核心模块 API 文档。

---

## 文档结构

```
docs/api/
├── README.md                    # 本文档
├── core_database.md             # 数据库模块
├── core_agent.md                # Agent 编排器
├── core_providers.md            # LLM 提供商
├── core_container.md            # 容器管理
├── container_runner.md          # 容器执行器
├── core_memory.md               # 记忆管理
├── core_heartbeat.md            # 定时任务
├── core_transcription.md        # 语音转录
├── core_mcp.md                  # MCP 工具
├── core_subagent.md             # 子代理
└── channels.md                  # 消息渠道
```

---

## 核心模块概览

### 数据流

```
用户消息
    ↓
[Channel] 接收消息 (channels/)
    ↓
[AgentOrchestrator] 处理消息 (core/agent.py)
    ├── [Database] 保存消息 (core/database.py)
    ├── [Memory] 检查记忆合并 (core/memory.py)
    └── [ContainerManager] 运行容器 (core/container.py)
            ↓
        [runner.py] 容器内执行
            ├── [Transcription] 语音转文字 (core/transcription.py)
            ├── [MCP] 外部工具 (core/mcp.py)
            └── [Providers] LLM 调用 (core/providers.py)
    ↓
[Channel] 发送回复
```

---

## 模块索引

### Core Modules

| 模块 | 功能 | 主要类 |
|-----|-----|-------|
| [core/database](core_database.md) | 数据持久化 | `Database`, `Message`, `Session` |
| [core/agent](core_agent.md) | 消息编排 | `AgentOrchestrator` |
| [core/providers](core_providers.md) | LLM 调用 | `ProviderManager`, `AnthropicProvider` |
| [core/container](core_container.md) | 容器管理 | `ContainerManager` |
| [core/memory](core_memory.md) | 记忆管理 | `MemoryConsolidator` |
| [core/heartbeat](core_heartbeat.md) | 定时任务 | `HeartbeatService` |
| [core/transcription](core_transcription.md) | 语音转录 | `OpenAIWhisperProvider` |
| [core/mcp](core_mcp.md) | 外部工具 | `MCPManager` |
| [core/subagent](core_subagent.md) | 并行任务 | `SubagentManager` |

### Container Modules

| 模块 | 功能 | 主要类 |
|-----|-----|-------|
| [container/runner](container_runner.md) | 容器执行 | `ContainerAgent`, `ToolRegistry` |

### Channel Modules

| 模块 | 功能 | 主要类 |
|-----|-----|-------|
| [channels/base](channels.md) | 渠道基类 | `BaseChannel` |
| [channels/wechat](channels.md) | 微信 | `WeChatChannel` |
| [channels/telegram](channels.md) | Telegram | `TelegramChannel` |
| [channels/feishu](channels.md) | 飞书 | `FeishuChannel` |

---

## 快速参考

### 启动 Agent

```python
from core.agent import AgentOrchestrator

config = {
    "workspace": "./data",
    "model": "claude-3-5-sonnet-20241022",
    "provider": "anthropic",
    "providers": {
        "anthropic": {"api_key": "sk-..."}
    },
    "channels": ["wechat"]
}

agent = AgentOrchestrator(config)
await agent.run()
```

### 发送消息

```python
from core.database import Database, Message
from datetime import datetime

db = Database("data/miniclaw.db")

msg = Message(
    id="msg-001",
    channel="wechat",
    chat_id="user123",
    sender_id="user123",
    sender_name="张三",
    content="你好",
    timestamp=datetime.now()
)

db.save_message(msg)
```

### 调用 LLM

```python
from core.providers import ProviderManager

manager = ProviderManager()
provider = manager.register_provider("anthropic", api_key="sk-...")

response = await provider.chat(
    messages=[{"role": "user", "content": "Hello"}],
    model="claude-3-5-sonnet-20241022"
)

print(response.content)
```

### 添加渠道

```python
from channels.wechat import WeChatChannel

config = {
    "nickname": "MiniClaw",
    "require_at_in_group": True
}

channel = WeChatChannel(config)
await channel.start(on_message_handler)
```

---

## 配置示例

完整配置示例见 `miniclaw/config_example.py`。

---

## 测试

运行测试：

```bash
cd miniclaw
python -m pytest tests/ -v
```

详见 [TESTS.md](../TESTS.md)。
