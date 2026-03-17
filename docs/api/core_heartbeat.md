# Core Heartbeat Module API Documentation

## Module: `core/heartbeat.py`

定时任务调度，周期性执行后台任务。

---

## Class: `HeartbeatTask`

心跳任务数据类。

### Constructor

#### `__init__(name: str, interval_minutes: int, prompt_template: str)`

初始化任务。

**Parameters:**
- `name` (str): 任务名称
- `interval_minutes` (int): 执行间隔（分钟）
- `prompt_template` (str): 提示词模板

**Attributes:**
- `last_run` (Optional[datetime]): 上次执行时间

---

### Methods

#### `should_run() -> bool`

检查是否应该执行。

**Returns:**
- `bool`: 是否到期执行

**Logic:**
- 如果从未执行，返回 True
- 如果距上次执行超过间隔，返回 True
- 否则返回 False

#### `mark_run() -> None`

标记为已执行。

**Behavior:**
- 设置 last_run 为当前时间

---

## Class: `HeartbeatService`

心跳服务，管理定时任务。

### Constructor

#### `__init__(agent, check_interval: int = 60)`

初始化心跳服务。

**Parameters:**
- `agent`: Agent 实例（用于执行任务）
- `check_interval` (int): 检查间隔（秒），默认 60

---

### Public Methods

#### `add_task(task: HeartbeatTask) -> None`

添加任务。

**Parameters:**
- `task` (HeartbeatTask): 任务对象

**Example:**
```python
task = HeartbeatTask(
    name="daily_summary",
    interval_minutes=1440,  # 每天
    prompt_template="Summarize today's activities"
)
service.add_task(task)
```

#### `remove_task(name: str) -> None`

移除任务。

**Parameters:**
- `name` (str): 任务名称

#### `start() -> None`

启动心跳服务。

**Behavior:**
- 在后台启动循环
- 定期检查并执行任务

#### `stop() -> None`

停止心跳服务。

---

### Private Methods

#### `async _check_and_run_tasks() -> None`

检查并运行到期任务。

**Behavior:**
- 遍历所有任务
- 检查 should_run()
- 执行到期的任务

#### `async _run_task(task: HeartbeatTask) -> None`

执行单个任务。

**Parameters:**
- `task` (HeartbeatTask): 任务对象

**Processing:**
1. 格式化提示词模板
2. 调用 agent 处理
3. 如果有响应，发送到会话
4. 标记任务为已执行

---

## Default Tasks

### daily_summary

**Interval:** 1440 minutes (24 hours)

**Prompt:**
```
Check if there are any daily tasks, reminders, or scheduled items for today.
Current time: {current_time}

Review the conversation history and memory...
```

### periodic_check

**Interval:** 30 minutes

**Prompt:**
```
Quick check: Current time is {current_time}.
Are there any pending tasks, reminders, or time-sensitive items?

Keep response brief. If nothing urgent, respond with "No action needed."
```

---

## Class: `SimpleReminderService`

简单提醒服务。

### Constructor

#### `__init__(db, send_callback: Callable[[str, str], Any])`

初始化提醒服务。

**Parameters:**
- `db`: 数据库实例
- `send_callback` (Callable): 发送消息的回调函数

---

### Methods

#### `async check_reminders() -> int`

检查并发送到期提醒。

**Returns:**
- `int`: 发送的提醒数量

---

## Usage Example

```python
import asyncio
from core.heartbeat import HeartbeatService, HeartbeatTask

async def main():
    agent = AgentOrchestrator(config)
    
    # 创建心跳服务
    heartbeat = HeartbeatService(agent, check_interval=60)
    
    # 添加自定义任务
    task = HeartbeatTask(
        name="hourly_check",
        interval_minutes=60,
        prompt_template="Check system status at {current_time}"
    )
    heartbeat.add_task(task)
    
    # 启动服务
    await heartbeat.start()
    
    # 运行主程序
    await agent.run()
    
    # 停止服务
    heartbeat.stop()

asyncio.run(main())
```

---

## Task Template Variables

| 变量 | 说明 | 示例 |
|-----|-----|-----|
| `{current_time}` | 当前时间 ISO 格式 | 2024-03-16T10:30:00 |
| `{session_name}` | 会话名称 | 张三 |
| `{session_id}` | 会话ID | wechat:user123 |
