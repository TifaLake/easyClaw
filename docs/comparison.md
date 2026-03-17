# NanoClaw vs NanoBot 对比分析

## 1. 总体对比

| 维度 | NanoClaw | NanoBot |
|------|----------|---------|
| **语言** | TypeScript (Node.js) | Python 3.11+ |
| **代码量** | ~6,000 行核心代码 | ~12,000 行核心代码 |
| **架构** | 同步 + 容器隔离 | 纯异步 (Asyncio) |
| **Agent 执行** | Docker 容器 | 同进程 |
| **设计哲学** | "Small enough to understand" | "Ultra-Lightweight + Research-Ready" |
| **目标用户** | 个人用户、Claude Code 用户 | 研究人员、开发者 |

---

## 2. 详细对比

### 2.1 架构设计

#### NanoClaw: 容器隔离架构
```
优势:
✅ 真正的安全隔离 - Agent 在容器中运行，无法访问主机
✅ 每个群组完全独立 - 文件系统、会话完全隔离
✅ Bash 操作安全 - 容器内的命令不会影响主机
✅ 适合运行不受信任的代码

劣势:
❌ 需要 Docker/Container 运行时
❌ 容器启动有延迟（秒级）
❌ 资源占用更高（每个容器）
❌ 跨容器通信复杂（使用文件 IPC）
```

#### NanoBot: 同进程异步架构
```
优势:
✅ 无外部依赖（纯 Python）
✅ 响应更快（无容器启动延迟）
✅ 资源占用低
✅ 代码更简单直接

劣势:
❌ 无进程隔离 - Agent 代码与主进程共享内存
❌ Bash 命令直接运行在主机（有安全风险）
❌ 需要依赖文件系统权限控制
```

### 2.2 消息处理

#### NanoClaw: 数据库轮询
```typescript
// 每 2 秒轮询 SQLite
while (true) {
  const { messages, newTimestamp } = getNewMessages(jids, lastTimestamp);
  if (messages.length > 0) {
    // 处理消息
  }
  await sleep(2000);
}
```
```
优势:
✅ 简单可靠，易于调试
✅ 消息持久化，不丢失
✅ 重启后可以从上次位置恢复

劣势:
❌ 延迟较高（平均 1 秒）
❌ 数据库轮询有性能开销
❌ 实时性不如事件驱动
```

#### NanoBot: 异步消息总线
```python
# 使用 asyncio.Queue
class MessageBus:
    def __init__(self):
        self.inbound: asyncio.Queue[InboundMessage] = asyncio.Queue()
        self.outbound: asyncio.Queue[OutboundMessage] = asyncio.Queue()

    async def consume_inbound(self) -> InboundMessage:
        return await self.inbound.get()  # 阻塞直到有消息
```
```
优势:
✅ 实时响应（无轮询延迟）
✅ 更低的 CPU 占用
✅ 更符合 Python 异步习惯

劣势:
❌ 消息在内存中（需要额外持久化）
❌ 重启会丢失未处理消息
❌ 调试稍微复杂（异步）
```

### 2.3 会话管理

#### NanoClaw: Claude SDK 会话
```
机制:
- 使用 Claude Agent SDK 的 resume 功能
- 会话 ID 存储在 SQLite
- 会话历史由 SDK 管理

优势:
✅ 原生支持 Claude 的连续对话
✅ SDK 自动处理上下文窗口

劣势:
❌ 依赖 Claude SDK（闭源）
❌ 对其他模型支持有限
```

#### NanoBot: 自建会话管理
```python
@dataclass
class Session:
    key: str  # channel:chat_id
    messages: list[dict]  # JSONL 格式存储
    last_consolidated: int  # 已整合消息数

class SessionManager:
    def get_history(self, max_messages: int = 500) -> list[dict]:
        # 返回未整合的历史
        unconsolidated = self.messages[self.last_consolidated:]
        return unconsolidated[-max_messages:]
```
```
优势:
✅ 模型无关，支持任何 LLM
✅ 显式的记忆整合机制
✅ JSONL 格式易于查看和编辑

劣势:
❌ 需要自己实现上下文管理
❌ 需要处理 token 限制
```

### 2.4 工具系统

#### NanoClaw: MCP + Claude SDK 工具
```
机制:
- 通过 MCP (Model Context Protocol) 暴露工具
- 容器内运行 Claude Agent SDK
- 工具由 SDK 管理

优势:
✅ 与 Claude Code 生态兼容
✅ MCP 是开放标准

劣势:
❌ 依赖 Claude SDK
❌ 工具定义在容器内
```

#### NanoBot: 自研 Tool Registry
```python
class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, Tool] = {}

    async def execute(self, name: str, params: dict) -> str:
        tool = self._tools.get(name)
        params = tool.cast_params(params)  # 类型转换
        errors = tool.validate_params(params)  # 参数验证
        return await tool.execute(**params)
```
```
优势:
✅ 完全控制工具定义和执行
✅ 易于添加新工具
✅ 统一的错误处理

劣势:
❌ 需要自己维护工具定义
```

### 2.5 配置系统

#### NanoClaw: 代码即配置
```
理念: "No configuration files. Customization = code changes."

机制:
- 配置常量在 config.ts 中
- 用户通过 Claude Code 修改代码
- 群组配置存储在 SQLite

优势:
✅ 配置灵活，可以编程
✅ 无配置解析开销
✅ 版本控制友好

劣势:
❌ 非程序员难以修改
❌ 需要重新部署才能生效
```

#### NanoBot: Pydantic 配置模型
```python
class Config(BaseSettings):
    agents: AgentsConfig
    channels: ChannelsConfig
    providers: ProvidersConfig
    gateway: GatewayConfig
    tools: ToolsConfig

# 支持环境变量覆盖
model_config = ConfigDict(env_prefix="NANOBOT_", env_nested_delimiter="__")
```
```
优势:
✅ 类型安全的配置验证
✅ JSON 配置文件易于编辑
✅ 环境变量支持
✅ 用户友好

劣势:
❌ 配置文件可能变得复杂
```

### 2.6 LLM Provider 支持

#### NanoClaw
```
支持: 主要通过 Claude API
其他模型: 通过 ANTHROPIC_BASE_URL 代理

优势:
✅ 原生 Claude 体验最佳

劣势:
❌ 其他模型支持有限
```

#### NanoBot
```python
# Provider Registry - 支持 20+ Provider
PROVIDERS = [
    ProviderSpec(name="openrouter", ...),
    ProviderSpec(name="deepseek", ...),
    ProviderSpec(name="anthropic", ...),
    # ... 20+ more
]

# 自动检测 Provider
provider_name = config.get_provider_name(model)  # "anthropic/claude-3.5-sonnet"
```
```
优势:
✅ 支持 20+ Provider
✅ 自动 Provider 检测
✅ 通过 LiteLLM 统一接口

劣势:
❌ 需要处理不同 Provider 的差异
```

### 2.7 通道系统

#### NanoClaw: Skill-based 通道
```typescript
// 通道通过 Skill 添加
// 1. 运行 /add-telegram
// 2. 添加 src/channels/telegram.ts
// 3. 调用 registerChannel() 自注册

registerChannel('telegram', (opts: ChannelOpts) => {
  if (!hasCredentials()) return null;
  return new TelegramChannel(opts);
});
```
```
优势:
✅ 核心代码保持精简
✅ 用户只安装需要的通道
✅ Skill 可版本控制

劣势:
❌ 安装通道需要 Claude Code
❌ 通道代码分散在 Skill 中
```

#### NanoBot: 内置 + 插件通道
```python
# 内置通道
class TelegramChannel(BaseChannel): ...
class DiscordChannel(BaseChannel): ...

# 通道发现机制
def discover_all() -> dict[str, type[BaseChannel]]:
    # 从 entry_points 加载插件
    for entry_point in metadata.entry_points(group="nanobot.channels"):
        channels[entry_point.name] = entry_point.load()
```
```
优势:
✅ pip install 即可使用
✅ 标准 Python 插件机制
✅ 内置通道开箱即用

劣势:
❌ 所有通道代码在主线
❌ 依赖较多
```

---

## 3. 优缺点总结

### NanoClaw

| 优点 | 缺点 |
|------|------|
| 真正的容器隔离，安全性高 | 需要 Docker，部署复杂 |
| 代码量小，易于理解 | 依赖 Claude SDK（闭源） |
| 群组完全隔离 | 通道需要 Skill 安装 |
| 数据库持久化可靠 | 轮询机制延迟较高 |
| 适合个人使用 | 多 Provider 支持有限 |

### NanoBot

| 优点 | 缺点 |
|------|------|
| 纯 Python，易于安装 | 无进程隔离 |
| 20+ LLM Provider 支持 | 代码量较大 |
| 异步架构，响应快 | 学习曲线较陡 |
| 配置系统完善 | 通道都在主线 |
| 适合研究和扩展 | Bash 直接运行在主机 |

---

## 4. 适用场景

### 选择 NanoClaw 如果你:
- 主要是 Claude 用户
- 需要运行不受信任的代码
- 重视安全隔离
- 喜欢通过 Claude Code 定制
- 不介意使用 Docker

### 选择 NanoBot 如果你:
- 需要使用不同的 LLM Provider
- 想要研究学习代码
- 需要快速部署
- 希望有更多内置功能
- 熟悉 Python 异步编程

---

## 5. 共同的优点（值得新设计继承）

1. **轻量级**: 两者都保持代码精简，易于理解
2. **群组隔离**: 都支持多群组，每个群组有独立的上下文
3. **定时任务**: 都支持 Cron/Interval/Once 任务
4. **CLI 体验**: 都提供良好的命令行交互
5. **开源**: MIT 协议，可自由修改

## 6. 共同的缺点（新设计应改进）

1. **配置分散**: 配置散落在代码和文件中
2. **通道实现复杂**: 添加新通道需要较多代码
3. **记忆管理**: 都使用简单的截断策略
4. **缺乏可视化**: 都没有 Web 界面
5. **测试覆盖**: 单元测试不够完善
