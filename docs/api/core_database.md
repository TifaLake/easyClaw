# Core Database Module API Documentation

## Module: `core/database.py`

数据持久化模块，提供 SQLite 数据库操作。

---

## Data Classes

### `Message`

消息数据类，表示一条聊天消息。

```python
@dataclass
class Message:
    id: str                          # 消息唯一标识
    channel: str                     # 渠道类型 (wechat/feishu/telegram)
    chat_id: str                     # 聊天ID (群ID/用户ID)
    sender_id: str                   # 发送者ID
    sender_name: str                 # 发送者昵称
    content: str                     # 消息内容
    timestamp: datetime              # 发送时间
    is_from_me: bool = False         # 是否自己发送
    is_bot_message: bool = False     # 是否是Bot消息
    media_type: Optional[str] = None # 媒体类型 (image/audio/video/file)
    media_url: Optional[str] = None  # 媒体文件路径/URL
    media_data: Optional[bytes] = None  # 媒体二进制数据
    media_text: Optional[str] = None # 媒体转录文字
```

**Methods:**

#### `to_dict() -> Dict[str, Any]`

将消息对象转换为字典格式。

**Returns:**
- `Dict[str, Any]`: 包含所有字段的字典

---

### `Session`

会话数据类，表示一个聊天会话。

```python
@dataclass
class Session:
    id: str                    # 会话ID (格式: channel:chat_id)
    name: str                  # 会话名称 (群名/用户名)
    channel: str               # 渠道类型
    chat_id: str               # 原始聊天ID
    created_at: datetime       # 创建时间
    last_active: datetime      # 最后活跃时间
    message_count: int = 0     # 消息计数
    is_active: bool = True     # 是否活跃
    config: Dict = field(default_factory=dict)  # 会话配置
```

---

### `ScheduledTask`

定时任务数据类。

```python
@dataclass
class ScheduledTask:
    id: str                    # 任务ID
    session_id: str            # 所属会话ID
    prompt: str                # 任务提示词
    schedule_type: str         # 调度类型 (once/interval/cron)
    schedule_value: str        # 调度值
    next_run: datetime         # 下次执行时间
    last_run: Optional[datetime]  # 上次执行时间
    last_result: Optional[str]    # 上次执行结果
    status: str                # 状态 (active/paused/completed)
    created_at: datetime       # 创建时间
```

---

## Class: `Database`

SQLite 数据库管理类。

### Constructor

#### `__init__(db_path: str = "data/miniclaw.db")`

初始化数据库连接并创建表结构。

**Parameters:**
- `db_path` (str): 数据库文件路径，默认 "data/miniclaw.db"

---

### Private Methods

#### `_connect() -> ContextManager[sqlite3.Connection]`

获取数据库连接的上下文管理器。

**Yields:**
- `sqlite3.Connection`: 数据库连接对象

**Features:**
- 自动设置 row_factory 为 sqlite3.Row
- 自动提交或回滚事务
- 自动关闭连接

#### `_init_db()`

初始化数据库表结构。

**Creates Tables:**
- `messages`: 消息表
- `sessions`: 会话表
- `tasks`: 定时任务表
- `state`: 系统状态表
- `model_usage`: 模型使用统计表

#### `_row_to_message(row: sqlite3.Row) -> Message`

将数据库行转换为 Message 对象。

**Parameters:**
- `row` (sqlite3.Row): 数据库行

**Returns:**
- `Message`: 消息对象

---

### Message Operations

#### `save_message(msg: Message) -> None`

保存消息到数据库。

**Parameters:**
- `msg` (Message): 要保存的消息对象

**Example:**
```python
msg = Message(
    id="msg-123",
    channel="wechat",
    chat_id="user456",
    sender_id="user456",
    sender_name="张三",
    content="你好",
    timestamp=datetime.now()
)
db.save_message(msg)
```

#### `get_recent_messages(channel: str, chat_id: str, limit: int = 50) -> List[Message]`

获取最近的聊天记录。

**Parameters:**
- `channel` (str): 渠道类型
- `chat_id` (str): 聊天ID
- `limit` (int): 返回消息数量上限，默认 50

**Returns:**
- `List[Message]`: 消息列表（按时间正序排列）

#### `get_messages_since(channel: str, chat_id: str, since: datetime, limit: int = 100) -> List[Message]`

获取指定时间之后的聊天记录。

**Parameters:**
- `channel` (str): 渠道类型
- `chat_id` (str): 聊天ID
- `since` (datetime): 起始时间
- `limit` (int): 返回消息数量上限，默认 100

**Returns:**
- `List[Message]`: 消息列表

---

### Session Operations

#### `get_or_create_session(channel: str, chat_id: str, name: str = "") -> Session`

获取或创建会话。

**Parameters:**
- `channel` (str): 渠道类型
- `chat_id` (str): 聊天ID
- `name` (str): 会话名称

**Returns:**
- `Session`: 会话对象（已存在则返回现有，否则创建新会话）

**Behavior:**
- 自动更新最后活跃时间和消息计数

#### `get_session(session_id: str) -> Optional[Session]`

通过ID获取会话。

**Parameters:**
- `session_id` (str): 会话ID

**Returns:**
- `Optional[Session]`: 会话对象或 None

#### `list_active_sessions() -> List[Session]`

列出所有活跃会话。

**Returns:**
- `List[Session]`: 活跃会话列表

#### `update_session_config(session_id: str, config: Dict) -> None`

更新会话配置。

**Parameters:**
- `session_id` (str): 会话ID
- `config` (Dict): 配置字典

---

### Task Operations

#### `schedule_task(session_id: str, prompt: str, run_at: datetime) -> str`

创建定时任务。

**Parameters:**
- `session_id` (str): 会话ID
- `prompt` (str): 任务提示词
- `run_at` (datetime): 执行时间

**Returns:**
- `str`: 任务ID

#### `get_pending_tasks() -> List[Dict]`

获取待执行的定时任务。

**Returns:**
- `List[Dict]`: 任务列表

#### `mark_task_completed(task_id: str, result: str) -> None`

标记任务为已完成。

**Parameters:**
- `task_id` (str): 任务ID
- `result` (str): 执行结果

---

### Statistics Operations

#### `log_model_usage(session_id: str, model: str, provider: str, input_tokens: int, output_tokens: int) -> None`

记录模型使用情况。

**Parameters:**
- `session_id` (str): 会话ID
- `model` (str): 模型名称
- `provider` (str): 提供商名称
- `input_tokens` (int): 输入token数
- `output_tokens` (int): 输出token数

#### `get_session_stats(session_id: str) -> Dict`

获取会话统计信息。

**Parameters:**
- `session_id` (str): 会话ID

**Returns:**
- `Dict`: 包含消息数、token使用量等统计信息

---

## Usage Example

```python
from core.database import Database, Message
from datetime import datetime

# 初始化数据库
db = Database("data/miniclaw.db")

# 保存消息
msg = Message(
    id="msg-001",
    channel="wechat",
    chat_id="user123",
    sender_id="user123",
    sender_name="张三",
    content="你好，MiniClaw！",
    timestamp=datetime.now(),
    is_from_me=False
)
db.save_message(msg)

# 获取最近消息
recent = db.get_recent_messages("wechat", "user123", limit=10)
for msg in recent:
    print(f"{msg.sender_name}: {msg.content}")

# 获取或创建会话
session = db.get_or_create_session("wechat", "user123", "张三")
print(f"Session: {session.name}, Messages: {session.message_count}")
```
