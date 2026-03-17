# Core Agent Module API Documentation

## Module: `core/agent.py`

Agent 编排器，协调各组件处理消息。

---

## Class: `AgentOrchestrator`

主编排器类，负责消息处理流程的协调。

### Constructor

#### `__init__(config: Dict[str, Any])`

初始化 Agent 编排器。

**Parameters:**
- `config` (Dict[str, Any]): 配置字典

**Config Options:**
```python
{
    "workspace": "./data",           # 工作目录
    "model": "claude-3-5-sonnet",    # 默认模型
    "provider": "anthropic",         # 默认提供商
    "providers": {...},              # 提供商配置
    "channels": ["wechat"],          # 启用的渠道
    "heartbeat_interval": 300,       # 心跳间隔（秒）
    "memory_threshold": 30000,       # 记忆合并阈值（token）
    "timeout": 300                   # 容器超时（秒）
}
```

**Initializes:**
- `Database`: 数据库实例
- `ContainerManager`: 容器管理器
- `ProviderManager`: LLM 提供商管理器
- `MemoryConsolidator`: 记忆合并器
- `HeartbeatService`: 心跳服务

---

### Public Methods

#### `async run() -> None`

启动 Agent，运行所有渠道。

**Behavior:**
1. 检查容器镜像是否存在
2. 清理孤儿容器
3. 启动所有配置的渠道
4. 启动调度器循环
5. 启动心跳服务
6. 等待所有任务完成

**Raises:**
- `KeyboardInterrupt`: 用户中断时优雅退出

**Example:**
```python
orchestrator = AgentOrchestrator(config)
await orchestrator.run()
```

---

### Private Methods

#### `async _handle_message(msg: Dict[str, Any]) -> str`

处理来自渠道的消息（核心方法）。

**Parameters:**
- `msg` (Dict[str, Any]): 消息字典
  ```python
  {
      "id": "msg-id",
      "channel": "wechat",
      "chat_id": "user123",
      "sender_id": "user123",
      "sender_name": "张三",
      "content": "你好",
      "timestamp": datetime.now(),
      "is_from_me": False,
      "media_type": None,      # 或 "image"/"audio"
      "media_url": None        # 媒体文件路径
  }
  ```

**Returns:**
- `str`: 回复内容

**Processing Flow:**
1. 创建 Message 对象并保存到数据库
2. 获取或创建会话
3. 检查是否需要记忆合并
4. 获取最近的聊天历史
5. 格式化上下文
6. 在容器中运行 Agent
7. 记录模型使用统计
8. 返回响应

#### `_format_context(messages: List[Message]) -> List[Dict]`

格式化消息上下文供 LLM 使用。

**Parameters:**
- `messages` (List[Message]): 消息列表

**Returns:**
- `List[Dict]`: 格式化后的上下文
  ```python
  [
      {"role": "user", "content": "[张三] 你好"},
      {"role": "assistant", "content": "[MiniClaw] 你好！有什么可以帮助的吗？"}
  ]
  ```

#### `_get_model_config(provider: str) -> Dict[str, Any]`

获取指定提供商的配置。

**Parameters:**
- `provider` (str): 提供商名称

**Returns:**
- `Dict[str, Any]`: 提供商配置

#### `async _scheduler_loop() -> None`

调度器循环，处理定时任务。

**Behavior:**
- 每 60 秒检查一次待执行的任务
- 执行到期的定时任务

---

## Usage Example

```python
import asyncio
from core.agent import AgentOrchestrator

config = {
    "workspace": "./data",
    "model": "claude-3-5-sonnet-20241022",
    "provider": "anthropic",
    "providers": {
        "anthropic": {
            "api_key": "sk-...",
            "temperature": 0.7
        }
    },
    "channels": ["wechat"],
    "wechat": {
        "nickname": "MiniClaw",
        "require_at_in_group": True
    }
}

async def main():
    agent = AgentOrchestrator(config)
    await agent.run()

if __name__ == "__main__":
    asyncio.run(main())
```

---

## Message Processing Flow

```
用户消息
    ↓
[Channel] 接收消息
    ↓
[AgentOrchestrator._handle_message]
    ├── 保存消息到数据库
    ├── 获取/创建会话
    ├── 检查记忆合并
    ├── 获取聊天历史
    ├── 格式化上下文
    ├── [ContainerManager] 运行容器
    │       ├── 准备输入数据
    │       ├── 启动 Docker 容器
    │       ├── [runner.py] 调用 LLM
    │       └── 返回结果
    ├── 记录使用统计
    └── 返回响应
    ↓
[Channel] 发送回复
```
