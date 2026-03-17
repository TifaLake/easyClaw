# Core Memory Module API Documentation

## Module: `core/memory.py`

记忆管理模块，处理长对话的上下文压缩。

---

## Class: `MemoryConsolidator`

记忆合并器，自动总结长对话历史。

### Theory

当对话超过 token 阈值时：
1. 提取旧消息
2. 使用 LLM 生成摘要
3. 保存到 memory.md
4. 后续对话引用摘要

### Constructor

#### `__init__(db: Database, workspace: Path, provider_manager, threshold_tokens: int = 30000, summary_model: str = "claude-3-5-sonnet-20241022")`

初始化记忆合并器。

**Parameters:**
- `db` (Database): 数据库实例
- `workspace` (Path): 工作区路径
- `provider_manager`: 提供商管理器
- `threshold_tokens` (int): 触发合并的 token 阈值，默认 30000
- `summary_model` (str): 用于摘要的模型

---

### Public Methods

#### `async maybe_consolidate(session: Session) -> bool`

检查并执行记忆合并。

**Parameters:**
- `session` (Session): 会话对象

**Returns:**
- `bool`: 是否执行了合并

**Logic:**
1. 获取未合并的消息
2. 如果少于 10 条，跳过
3. 估算 token 数（字符数 / 4）
4. 如果低于阈值，跳过
5. 生成摘要
6. 保存到 memory.md

**Example:**
```python
consolidator = MemoryConsolidator(db, workspace, provider)
consolidated = await consolidator.maybe_consolidate(session)
if consolidated:
    print(f"会话 {session.name} 的记忆已合并")
```

---

### Private Methods

#### `_get_unconsolidated_messages(session: Session) -> List[Message]`

获取未合并的消息。

**Parameters:**
- `session` (Session): 会话对象

**Returns:**
- `List[Message]`: 消息列表

#### `async _generate_summary(session: Session, messages: List[Message]) -> Optional[str]`

生成消息摘要。

**Parameters:**
- `session` (Session): 会话对象
- `messages` (List[Message]): 消息列表

**Returns:**
- `Optional[str]`: 摘要内容或 None

**Prompt Template:**
```
Summarize the following conversation concisely. Capture:
1. Key facts and information shared
2. User preferences or constraints mentioned
3. Any tasks or commitments made
4. Important context for future conversations

Conversation:
{messages}

Summary:
```

#### `_save_summary(session: Session, summary: str) -> None`

保存摘要到文件。

**Parameters:**
- `session` (Session): 会话对象
- `summary` (str): 摘要内容

**Output Format:** (memory.md)
```markdown
# MiniClaw Memory

## Session: {channel}:{chat_id} ({name})

**Consolidated:** {timestamp}
**Messages:** {count}

{summary}

---
```

---

## Class: `SimpleMemoryManager`

简单记忆管理器，手动添加关键信息。

### Constructor

#### `__init__(db: Database, workspace: Path)`

初始化记忆管理器。

---

### Methods

#### `add_memory(session_id: str, content: str, importance: str = "normal") -> None`

添加记忆。

**Parameters:**
- `session_id` (str): 会话ID
- `content` (str): 记忆内容
- `importance` (str): 重要程度 ("low"/"normal"/"high"/"critical")

**Example:**
```python
manager.add_memory(
    session_id="wechat:user123",
    content="用户是 Python 开发者",
    importance="high"
)
```

#### `get_memories(session_id: str, min_importance: str = "low") -> List[Dict]`

获取记忆。

**Parameters:**
- `session_id` (str): 会话ID
- `min_importance` (str): 最小重要程度

**Returns:**
- `List[Dict]`: 记忆列表

#### `search_memories(session_id: str, query: str) -> List[Dict]`

搜索记忆。

**Parameters:**
- `session_id` (str): 会话ID
- `query` (str): 搜索关键词

**Returns:**
- `List[Dict]`: 匹配的记忆

---

## Memory Format

### File Location

```
workspace/
├── memory.md          # 自动生成的摘要
└── memories/
    └── {session_id}.json   # 手动添加的记忆
```

### memory.md Example

```markdown
# MiniClaw Memory

## Session: wechat:user123 (张三)

**Consolidated:** 2024-03-16 10:30:00
**Messages:** 150

用户张三是一名 Python 开发者，正在学习 AI。
他对机器学习感兴趣，希望构建一个聊天机器人。
之前讨论过使用 Claude API 和 Docker 部署。

---

## Session: telegram:group456 (AI交流群)

**Consolidated:** 2024-03-16 12:00:00
**Messages:** 300

群组主要讨论 AI 技术。
常见话题：LLM、RAG、Agent。
用户 prefer 中文回复。

---
```

---

## Usage Example

```python
import asyncio
from pathlib import Path
from core.memory import MemoryConsolidator, SimpleMemoryManager
from core.database import Database

async def main():
    db = Database("data/miniclaw.db")
    workspace = Path("./data")
    
    # 自动记忆合并
    consolidator = MemoryConsolidator(
        db=db,
        workspace=workspace,
        provider_manager=provider_mgr,
        threshold_tokens=30000
    )
    
    session = db.get_session("wechat:user123")
    consolidated = await consolidator.maybe_consolidate(session)
    
    # 手动记忆管理
    manager = SimpleMemoryManager(db, workspace)
    manager.add_memory(
        session_id="wechat:user123",
        content="用户生日是 3 月 15 日",
        importance="high"
    )
    
    memories = manager.get_memories("wechat:user123")
    for m in memories:
        print(f"[{m['importance']}] {m['content']}")

asyncio.run(main())
```

---

## Best Practices

1. **自动合并**: 让 consolidator 自动处理长对话
2. **关键信息**: 使用 SimpleMemoryManager 记录重要事实
3. **重要性分级**: 
   - `critical`: 用户身份、偏好
   - `high`: 重要事实、约束
   - `normal`: 一般信息
   - `low`: 临时信息
4. **定期清理**: 过时记忆可以删除或降低重要性
