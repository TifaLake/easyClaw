# NanoBot 功能解释

## 1. 记忆整合 (Memory Consolidation)

### 是什么？
记忆整合是指当对话历史过长时，自动将旧消息总结成摘要，以节省 Token 并保持上下文有效。

### 为什么需要？
LLM 有上下文窗口限制（如 Claude 100K tokens）。当对话太长时：
- 无法加载完整历史
- Token 费用增加
- 模型注意力分散

### NanoBot 的实现
```
对话历史 (500 条消息)
    ↓
当超过 token 阈值 (如 50K)
    ↓
调用 LLM 生成摘要:
"用户询问 Python 教程，已推荐 Flask 和 Django..."
    ↓
保存到 MEMORY.md
    ↓
清空旧消息，保留摘要
```

### 简化版实现思路
```python
class MemoryConsolidator:
    def maybe_consolidate(self, session):
        # 计算当前消息 token 数
        tokens = count_tokens(session.messages)
        
        if tokens > THRESHOLD (e.g., 50K):
            # 取一半旧消息生成摘要
            old_msgs = session.messages[:len(session.messages)//2]
            summary = generate_summary(old_msgs)
            
            # 保存摘要
            append_to_memory(f"## Conversation Summary\n{summary}")
            
            # 标记这些消息已整合
            session.last_consolidated = len(session.messages)//2
```

### MiniClaw 是否需要？
**建议**: 可以实现简化版。因为：
- 容器内已有 `memory.md` 文件
- 只需在 token 超过阈值时触发
- 不需要复杂的分层记忆

---

## 2. 心跳服务 (Heartbeat Service)

### 是什么？
心跳是定期执行的背景任务，比如：
- 每 30 分钟检查一次待办事项
- 每天早 8 点发送日程提醒
- 监控系统状态

### 为什么需要？
用户可能有周期性需求：
- "每天早上 9 点给我发天气"
- "每小时检查一次邮件"
- "周五下午总结本周工作"

### NanoBot 的实现
```
┌────────────────────────────────────────┐
│           Heartbeat Service            │
│  ┌─────────────┐    ┌──────────────┐  │
│  │ Every 30min │───▶│ 1. Query LLM │  │
│  │             │    │    "What's   │  │
│  │             │    │    pending?" │  │
│  └─────────────┘    └──────┬───────┘  │
│                            │          │
│  ┌─────────────┐    ┌──────▼───────┐  │
│  │ If tasks    │◀───│ 2. LLM       │  │
│  │ found       │    │   suggests   │  │
│  └──────┬──────┘    │   actions    │  │
│         │           └──────────────┘  │
│  ┌──────▼──────┐                      │
│  │ 3. Execute  │                      │
│  │    via      │                      │
│  │    Agent    │                      │
│  └─────────────┘                      │
└────────────────────────────────────────┘
```

### 工作流程
1. **定时触发**: 每 N 分钟/小时/天
2. **生成提示**: "当前时间 X，检查是否有待办事项"
3. **LLM 决策**: 分析记忆和上下文，决定是否需要行动
4. **执行任务**: 如需行动，调用 Agent 执行
5. **通知用户**: 通过通道发送结果

### 使用场景示例
```
用户: "每天早上 9 点提醒我当天的会议"
Bot: 创建定时任务 (cron: 0 9 * * *)

第二天 9:00:
心跳触发 → 查询日历 → 生成提醒 → 发送消息
```

### MiniClaw 是否需要？
**建议**: 可以实现简化版。因为：
- 已有 `tasks` 表支持定时任务
- 只需在 scheduler_loop 中添加 heartbeat 逻辑
- 不需要像 NanoBot 那样复杂的 LLM 决策

简化版心跳:
```python
async def heartbeat_loop(self):
    while self.running:
        # 每 30 分钟检查一次
        await asyncio.sleep(30 * 60)
        
        # 简单逻辑：检查是否有周期性任务
        for session in self.db.list_active_sessions():
            # 检查是否需要发送状态更新
            if session.needs_update():
                await self.send_heartbeat_message(session)
```

---

## 3. 流式输出 (Streaming)

### 是什么？
LLM 生成内容时实时显示，而不是等全部生成完再显示。

### 效果对比

**非流式** (MiniClaw 当前):
```
用户: 写一首诗
[等待 5 秒]
Bot: [完整诗歌一次性出现]
```

**流式** (NanoBot):
```
用户: 写一首诗
Bot: 春 [0.5s]
Bot: 春风 [1s]
Bot: 春风吹 [1.5s]
Bot: 春风吹又 [2s]
...
```

### 技术实现
```python
async def stream_chat(self, messages):
    response = await client.chat.completions.create(
        messages=messages,
        stream=True  # 关键参数
    )
    
    async for chunk in response:
        content = chunk.choices[0].delta.content
        if content:
            yield content  # 实时发送给用户
```

### MiniClaw 是否需要？
**可选**: 提升用户体验，但不是核心功能。
- 通道需支持实时消息更新
- 需要修改容器 runner 支持流式
- 对 CLI 体验提升明显

---

## 总结：MiniClaw 应该实现哪些？

| 功能 | 优先级 | 理由 |
|------|--------|------|
| **记忆整合** | ⭐⭐⭐⭐ | 长期使用必需，避免 Token 溢出 |
| **心跳服务** | ⭐⭐⭐ | 定时任务扩展，但可用 cron 替代 |
| **流式输出** | ⭐⭐ | 体验优化，非必需 |
| **更多通道** | ⭐⭐ | 根据需求添加 |
| **图片/语音** | ⭐ | 复杂度较高 |

### 建议实现顺序
1. **记忆整合** (轻量级，已有基础)
2. **增强定时任务** (扩展已有 scheduler)
3. **流式输出** (如果有余力)
