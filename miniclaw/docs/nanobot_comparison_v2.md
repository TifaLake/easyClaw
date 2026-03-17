# MiniClaw vs NanoBot 功能对比 (v2.0)

## 版本信息
- MiniClaw: v2.0 (4845 行)
- NanoBot: v0.1.4 (~12000 行)

## ✅ 已实现的核心功能

### 多模型支持
| 模型 | NanoBot | MiniClaw |
|------|---------|----------|
| Claude | ✅ | ✅ |
| GPT-4 | ✅ | ✅ |
| DeepSeek | ✅ | ✅ |
| OpenRouter | ✅ | ✅ |
| SiliconFlow | ✅ | ✅ |

### 通道支持
| 通道 | NanoBot | MiniClaw | 说明 |
|------|---------|----------|------|
| **微信** | ✅ | ✅ | 完整支持 |
| **飞书** | ✅ | ✅ | 完整支持 |
| **Telegram** | ✅ | ✅ | 完整支持 |
| **Discord** | ✅ | ❌ | 已移除 |
| **Slack** | ✅ | ❌ | 可用但未实现 |
| **WhatsApp** | ✅ | ❌ | 可用但未实现 |
| **Email** | ✅ | ❌ | 可用但未实现 |
| **QQ** | ✅ | ❌ | 可用但未实现 |

### 架构与存储
| 功能 | NanoBot | MiniClaw | 说明 |
|------|---------|----------|------|
| **SQLite** | ❌ JSONL | ✅ | MiniClaw 更优 |
| **容器隔离** | ❌ | ✅ | MiniClaw 独有 |
| **MCP 支持** | ✅ | ✅ | 已添加 |
| **子代理** | ✅ | ✅ | 已添加 |
| **记忆整合** | ✅ | ✅ | 已添加 |
| **心跳服务** | ✅ | ✅ | 已添加 |
| **流式输出** | ✅ | ❌ | NanoBot 独有 |
| **图片/语音** | ✅ | ❌ | NanoBot 独有 |

## 🔍 新增功能详解

### 记忆整合 (Memory Consolidation)

**作用**: 当对话历史超过 token 阈值（默认 30K）时，自动将旧消息总结成摘要。

**流程**:
```
用户对话积累 (超过 30K tokens)
    ↓
自动触发记忆整合
    ↓
调用 LLM 生成摘要
    ↓
保存到 memory.md
    ↓
后续对话可引用摘要
```

**配置**:
```python
CONFIG = {
    "memory_threshold": 30000,  # 触发阈值（tokens）
}
```

### 心跳服务 (Heartbeat Service)

**作用**: 定期执行主动任务，如：
- 每天早上检查日程
- 每小时检查待办事项
- 定期发送状态更新

**默认任务**:
- `daily_summary`: 每日总结（每 24 小时）
- `periodic_check`: 定期检查（每 30 分钟）

**配置**:
```python
CONFIG = {
    "heartbeat_interval": 300,  # 检查间隔（秒）
}
```

## 📊 代码量对比

```
NanoBot:  ~12,000 行 (Python)
MiniClaw:  ~4,800 行 (Python)  (+330 行 from v1.0)

MiniClaw v2.0 核心模块:
- core/        ~2,500 行
  - database.py     439 行
  - container.py    252 行
  - providers.py    428 行
  - agent.py        413 行
  - mcp.py          242 行  ✅新增
  - subagent.py     324 行  ✅新增
  - memory.py       217 行  ✅新增
  - heartbeat.py    227 行  ✅新增

- channels/    ~900 行
  - wechat.py       217 行
  - feishu.py       223 行
  - telegram.py     155 行
  - base.py          65 行

- container/     ~600 行
  - runner_v2.py    568 行  ✅增强
  - runner.py       456 行

- 其他           ~800 行
```

## 🎯 功能对比总结

### NanoBot 优势
1. **更多通道**: 10+ vs 3
2. **流式输出**: 实时生成显示
3. **多模态**: 图片、语音支持
4. **PyPI 包**: pip install nanobot-ai

### MiniClaw 优势
1. **容器隔离**: Docker 安全沙箱
2. **SQLite**: ACID 事务
3. **代码精简**: 4800 vs 12000 行
4. **学习友好**: 代码清晰

## ✅ NanoBot 核心功能覆盖

| 功能 | 状态 | 说明 |
|------|------|------|
| 多模型 Provider | ✅ | 5+ 模型原生支持 |
| 微信/飞书/Telegram | ✅ | 3 个主要通道 |
| MCP 支持 | ✅ | 完整 MCP 客户端 |
| 子代理 | ✅ | 并行任务执行 |
| 定时任务 | ✅ | Cron/interval/once |
| 记忆整合 | ✅ | 自动总结长对话 |
| 心跳服务 | ✅ | 定期主动任务 |
| Shell 工具 | ✅ | 安全命令执行 |
| 容器隔离 | ✅ | Docker 沙箱 |
| SQLite | ✅ | 结构化存储 |

## 🚀 仍缺失的功能

| 功能 | 优先级 | 说明 |
|------|--------|------|
| 流式输出 | ⭐⭐⭐ | 实时显示生成过程 |
| 图片/语音 | ⭐⭐⭐ | 多模态支持 |
| 更多通道 | ⭐⭐ | Slack, WhatsApp, QQ |
| Web 界面 | ⭐⭐ | 可视化配置 |
| PyPI 包 | ⭐ | pip 安装 |

## 💡 选择建议

### 选择 NanoBot 如果:
- 需要尽可能多的通道
- 需要流式输出体验
- 需要图片/语音支持
- 想直接 pip 安装使用

### 选择 MiniClaw 如果:
- 重视安全隔离（容器）
- 想学习研究代码
- 需要 SQLite 查询能力
- 偏好简洁可控的代码

## 📝 更新日志

### v2.0 (当前)
- ✅ 添加记忆整合 (memory.py)
- ✅ 添加心跳服务 (heartbeat.py)
- ✅ 移除 Discord 支持
- ✅ 更新文档

### v1.0
- ✅ 基础框架
- ✅ 微信/飞书/Telegram
- ✅ Docker 容器
- ✅ SQLite 存储
- ✅ 多模型支持
