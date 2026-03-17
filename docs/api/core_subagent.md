# Core Subagent Module API Documentation

## Module: `core/subagent.py`

子代理管理，支持并行任务执行。

---

## Data Classes

### `SubagentTask`

子代理任务数据类。

```python
@dataclass
class SubagentTask:
    task_id: str                    # 任务ID
    session_id: str                 # 所属会话ID
    prompt: str                     # 任务提示词
    parent_message_id: Optional[str]  # 父消息ID
    status: str = "pending"          # 状态 (pending/running/completed/failed/cancelled)
    result: Optional[str] = None     # 执行结果
    error: Optional[str] = None      # 错误信息
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    timeout_seconds: int = 300       # 超时时间
    depends_on: Optional[str] = None # 依赖的任务ID
```

**Status Values:**
- `pending`: 等待执行
- `running`: 执行中
- `completed`: 已完成
- `failed`: 失败
- `cancelled`: 已取消

---

## Class: `Subagent`

子代理执行器。

### Constructor

#### `__init__(db: Database, provider_manager)`

初始化子代理。

**Parameters:**
- `db` (Database): 数据库实例
- `provider_manager`: 提供商管理器

---

### Methods

#### `async execute_task(task: SubagentTask) -> str`

执行任务。

**Parameters:**
- `task` (SubagentTask): 任务对象

**Returns:**
- `str`: 执行结果

**Processing:**
1. 更新状态为 running
2. 构建提示词
3. 调用 LLM
4. 处理工具调用
5. 更新状态和结果
6. 返回结果

**Example:**
```python
task = SubagentTask(
    task_id="task-001",
    session_id="session-001",
    prompt="分析这段文本的情感倾向"
)
result = await subagent.execute_task(task)
```

---

## Class: `SubagentManager`

子代理任务管理器。

### Constructor

#### `__init__(db: Database, provider_manager)`

初始化管理器。

---

### Methods

#### `spawn_task(session_id: str, prompt: str, parent_message_id: Optional[str] = None, timeout: int = 300, depends_on: Optional[str] = None) -> str`

创建新任务。

**Parameters:**
- `session_id` (str): 会话ID
- `prompt` (str): 任务提示词
- `parent_message_id` (Optional[str]): 父消息ID
- `timeout` (int): 超时时间
- `depends_on` (Optional[str]): 依赖的任务ID

**Returns:**
- `str`: 任务ID

**Example:**
```python
task_id = manager.spawn_task(
    session_id="wechat:user123",
    prompt="搜索关于 Python 异步编程的资料"
)
```

#### `get_task_status(task_id: str) -> Optional[Dict]`

获取任务状态。

**Parameters:**
- `task_id` (str): 任务ID

**Returns:**
- `Optional[Dict]`: 任务状态字典或 None

#### `cancel_task(task_id: str) -> bool`

取消任务。

**Parameters:**
- `task_id` (str): 任务ID

**Returns:**
- `bool`: 是否成功取消

#### `list_session_tasks(session_id: str) -> List[Dict]`

列出会话的所有任务。

**Parameters:**
- `session_id` (str): 会话ID

**Returns:**
- `List[Dict]`: 任务列表

#### `async execute_parallel(task_ids: List[str]) -> List[str]`

并行执行多个任务。

**Parameters:**
- `task_ids` (List[str]): 任务ID列表

**Returns:**
- `List[str]`: 结果列表

**Example:**
```python
# 创建多个任务
task_ids = [
    manager.spawn_task(session_id, "分析 A"),
    manager.spawn_task(session_id, "分析 B"),
    manager.spawn_task(session_id, "分析 C")
]

# 并行执行
results = await manager.execute_parallel(task_ids)
```

#### `async execute_sequential(task_ids: List[str]) -> List[str]`

顺序执行多个任务（考虑依赖）。

**Parameters:**
- `task_ids` (List[str]): 任务ID列表

**Returns:**
- `List[str]`: 结果列表

---

## Use Cases

### 1. 并行分析

同时执行多个独立分析：

```python
async def parallel_analysis(text):
    tasks = [
        manager.spawn_task(session_id, f"情感分析: {text}"),
        manager.spawn_task(session_id, f"关键词提取: {text}"),
        manager.spawn_task(session_id, f"摘要生成: {text}")
    ]
    
    results = await manager.execute_parallel(tasks)
    return {
        "sentiment": results[0],
        "keywords": results[1],
        "summary": results[2]
    }
```

### 2. 依赖任务

有依赖关系的任务链：

```python
# 任务 A: 搜索
task_a = manager.spawn_task(session_id, "搜索相关资料")

# 任务 B: 分析（依赖 A）
task_b = manager.spawn_task(
    session_id, 
    "分析搜索结果",
    depends_on=task_a
)

# 任务 C: 总结（依赖 B）
task_c = manager.spawn_task(
    session_id,
    "生成最终报告",
    depends_on=task_b
)

await manager.execute_sequential([task_a, task_b, task_c])
```

### 3. 超时控制

设置任务超时：

```python
task_id = manager.spawn_task(
    session_id,
    "复杂计算",
    timeout=60  # 1分钟超时
)
```

---

## Usage Example

```python
import asyncio
from core.subagent import SubagentManager, SubagentTask
from core.database import Database

async def main():
    db = Database("data/miniclaw.db")
    
    manager = SubagentManager(db, provider_mgr)
    
    # 创建并行任务
    task_ids = []
    for i in range(3):
        task_id = manager.spawn_task(
            session_id="wechat:user123",
            prompt=f"分析方面 {i+1}"
        )
        task_ids.append(task_id)
    
    # 并行执行
    print("执行任务...")
    results = await manager.execute_parallel(task_ids)
    
    for task_id, result in zip(task_ids, results):
        print(f"任务 {task_id}: {result[:100]}...")
    
    # 检查状态
    for task_id in task_ids:
        status = manager.get_task_status(task_id)
        print(f"{task_id}: {status['status']}")

asyncio.run(main())
```

---

## Best Practices

1. **任务粒度**: 保持任务小而专注
2. **超时设置**: 为长时间任务设置合理超时
3. **错误处理**: 检查任务状态和错误信息
4. **依赖管理**: 明确任务间依赖关系
5. **资源控制**: 避免同时运行过多任务
