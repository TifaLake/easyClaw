# MiniClaw V2 设计方案

> **定位**: 带容器隔离的轻量级 AI Agent，专注微信/飞书，Python 实现，SQLite 存储

---

## 1. 核心设计原则

### 1.1 安全优先
- **容器隔离**: Agent 代码在 Docker 容器中运行，与主机隔离
- **最小权限**: 容器只挂载必要的目录
- **资源限制**: CPU/内存限制，超时自动终止

### 1.2 实用主义
- **SQLite**: 可靠的消息持久化，支持 SQL 查询
- **微信/飞书**: 专注国内常用平台，深度优化
- **Python 生态**: 丰富的库支持，易于维护

### 1.3 简洁架构
- 核心代码 < 5000 行
- 清晰的模块边界
- 最小外部依赖

---

## 2. 架构设计

### 2.1 整体架构

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           HOST (Main Process)                            │
│                              Python + SQLite                             │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  ┌──────────────────┐         ┌──────────────────┐                      │
│  │   WeChat Channel │────────▶│                  │                      │
│  │   (itchat-uos)   │         │                  │                      │
│  └──────────────────┘         │   Message        │                      │
│                               │   Router         │      ┌──────────────┐│
│  ┌──────────────────┐         │                  │      │   SQLite     ││
│  │   Feishu Channel │────────▶│  - receive       │─────▶│   Database   ││
│  │   (lark-sdk)     │         │  - queue         │      │              ││
│  └──────────────────┘         │  - dispatch      │      │ messages     ││
│                               │                  │      │ sessions     ││
│  ┌──────────────────┐         └────────┬─────────┘      │ tasks        ││
│  │   CLI Channel    │◀─────────────────┘                └──────────────┘│
│  └──────────────────┘                                                   │
│                                                                          │
│  ┌─────────────────────────────────────────────────────────────────────┐│
│  │                    Container Manager                                 ││
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐              ││
│  │  │ Container #1 │  │ Container #2 │  │ Container #n │              ││
│  │  │ (WeChat G1)  │  │ (Feishu G2)  │  │ (Task Run)   │              ││
│  │  └──────────────┘  └──────────────┘  └──────────────┘              ││
│  │                                                                    ││
│  │  Features:                                                         ││
│  │  - Per-group isolation    - Volume mounts   - Timeout/kill         ││
│  └─────────────────────────────────────────────────────────────────────┘│
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### 2.2 文件结构

```
miniclaw/
├── core/
│   ├── __init__.py
│   ├── agent.py         # Agent 循环和 LLM 交互
│   ├── container.py     # Docker 容器管理
│   ├── database.py      # SQLite 操作
│   └── config.py        # 配置管理
│
├── channels/
│   ├── __init__.py
│   ├── base.py          # 通道基类
│   ├── wechat.py        # 微信通道 (itchat-uos)
│   └── feishu.py        # 飞书通道 (lark-sdk)
│
├── container/
│   ├── Dockerfile       # Agent 容器镜像
│   ├── runner.py        # 容器内运行的 Agent
│   └── tools.py         # 容器内工具
│
├── miniclaw.py          # 主入口
├── config.py            # 用户配置
└── requirements.txt
```

---

## 3. 核心模块详解

### 3.1 数据库层 (core/database.py)

```python
"""
SQLite database for message persistence.
Uses sync API (sqlite3) for simplicity with async wrapper.
"""

import sqlite3
import json
from datetime import datetime
from dataclasses import dataclass
from typing import Optional, List
from contextlib import contextmanager


@dataclass
class Message:
    id: str                    # UUID
    channel: str               # "wechat" | "feishu"
    chat_id: str               # 群 ID / 用户 ID
    sender_id: str             # 发送者 ID
    sender_name: str           # 发送者昵称
    content: str               # 消息内容
    timestamp: datetime
    is_from_me: bool = False
    is_bot_message: bool = False


@dataclass
class Session:
    id: str                    # channel:chat_id
    group_name: str            # 群组名称
    created_at: datetime
    last_active: datetime
    message_count: int = 0


class Database:
    """SQLite database manager."""
    
    def __init__(self, db_path: str = "data/miniclaw.db"):
        self.db_path = db_path
        self._init_db()
    
    def _init_db(self):
        """Initialize database schema."""
        with self._connect() as conn:
            conn.executescript("""
                -- 消息表
                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    channel TEXT NOT NULL,
                    chat_id TEXT NOT NULL,
                    sender_id TEXT NOT NULL,
                    sender_name TEXT,
                    content TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    is_from_me INTEGER DEFAULT 0,
                    is_bot_message INTEGER DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS idx_messages_chat 
                    ON messages(channel, chat_id, timestamp);
                CREATE INDEX IF NOT EXISTS idx_messages_time 
                    ON messages(timestamp);
                
                -- 会话表（群组管理）
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    group_name TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    last_active TEXT NOT NULL,
                    message_count INTEGER DEFAULT 0,
                    is_active INTEGER DEFAULT 1,
                    container_config TEXT  -- JSON: mounts, timeout, etc.
                );
                
                -- 任务表（定时任务）
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    prompt TEXT NOT NULL,
                    schedule_type TEXT,  -- 'once', 'interval', 'cron'
                    schedule_value TEXT,
                    next_run TEXT,
                    last_run TEXT,
                    status TEXT DEFAULT 'active',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions(id)
                );
                CREATE INDEX IF NOT EXISTS idx_tasks_next_run 
                    ON tasks(next_run) WHERE status = 'active';
                
                -- 系统状态表
                CREATE TABLE IF NOT EXISTS state (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
            """)
    
    @contextmanager
    def _connect(self):
        """Get database connection."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    
    # --------------------------------------------------------
    # Message Operations
    # --------------------------------------------------------
    
    def save_message(self, msg: Message) -> None:
        """Save a message to database."""
        with self._connect() as conn:
            conn.execute("""
                INSERT INTO messages 
                (id, channel, chat_id, sender_id, sender_name, content, 
                 timestamp, is_from_me, is_bot_message)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                msg.id, msg.channel, msg.chat_id, msg.sender_id,
                msg.sender_name, msg.content, msg.timestamp.isoformat(),
                int(msg.is_from_me), int(msg.is_bot_message)
            ))
    
    def get_messages_since(
        self, 
        channel: str, 
        chat_id: str, 
        since: datetime,
        limit: int = 100
    ) -> List[Message]:
        """Get messages since a timestamp."""
        with self._connect() as conn:
            rows = conn.execute("""
                SELECT * FROM messages
                WHERE channel = ? AND chat_id = ? AND timestamp > ?
                  AND is_bot_message = 0
                ORDER BY timestamp
                LIMIT ?
            """, (channel, chat_id, since.isoformat(), limit)).fetchall()
            
            return [self._row_to_message(row) for row in rows]
    
    def get_recent_messages(
        self,
        channel: str,
        chat_id: str,
        limit: int = 50
    ) -> List[Message]:
        """Get recent messages for a chat."""
        with self._connect() as conn:
            rows = conn.execute("""
                SELECT * FROM messages
                WHERE channel = ? AND chat_id = ? AND is_bot_message = 0
                ORDER BY timestamp DESC
                LIMIT ?
            """, (channel, chat_id, limit)).fetchall()
            
            return [self._row_to_message(row) for row in reversed(rows)]
    
    def _row_to_message(self, row: sqlite3.Row) -> Message:
        """Convert database row to Message object."""
        return Message(
            id=row['id'],
            channel=row['channel'],
            chat_id=row['chat_id'],
            sender_id=row['sender_id'],
            sender_name=row['sender_name'],
            content=row['content'],
            timestamp=datetime.fromisoformat(row['timestamp']),
            is_from_me=bool(row['is_from_me']),
            is_bot_message=bool(row['is_bot_message'])
        )
    
    # --------------------------------------------------------
    # Session Operations
    # --------------------------------------------------------
    
    def get_or_create_session(
        self, 
        channel: str, 
        chat_id: str,
        group_name: str = ""
    ) -> Session:
        """Get existing session or create new one."""
        session_id = f"{channel}:{chat_id}"
        
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE id = ?", (session_id,)
            ).fetchone()
            
            if row:
                # Update last_active
                conn.execute(
                    "UPDATE sessions SET last_active = ? WHERE id = ?",
                    (datetime.now().isoformat(), session_id)
                )
                return Session(
                    id=row['id'],
                    group_name=row['group_name'],
                    created_at=datetime.fromisoformat(row['created_at']),
                    last_active=datetime.now()
                )
            
            # Create new session
            now = datetime.now()
            conn.execute("""
                INSERT INTO sessions (id, group_name, created_at, last_active)
                VALUES (?, ?, ?, ?)
            """, (session_id, group_name or chat_id, now.isoformat(), now.isoformat()))
            
            return Session(
                id=session_id,
                group_name=group_name or chat_id,
                created_at=now,
                last_active=now
            )
    
    def list_active_sessions(self) -> List[Session]:
        """List all active sessions."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM sessions WHERE is_active = 1 ORDER BY last_active DESC"
            ).fetchall()
            return [Session(
                id=row['id'],
                group_name=row['group_name'],
                created_at=datetime.fromisoformat(row['created_at']),
                last_active=datetime.fromisoformat(row['last_active']),
                message_count=row['message_count']
            ) for row in rows]
    
    # --------------------------------------------------------
    # Task Operations
    # --------------------------------------------------------
    
    def save_task(self, task_id: str, session_id: str, prompt: str,
                  schedule_type: str, schedule_value: str, next_run: datetime) -> None:
        """Save a scheduled task."""
        with self._connect() as conn:
            conn.execute("""
                INSERT INTO tasks 
                (id, session_id, prompt, schedule_type, schedule_value, next_run, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (task_id, session_id, prompt, schedule_type, schedule_value,
                  next_run.isoformat(), datetime.now().isoformat()))
    
    def get_due_tasks(self) -> List[dict]:
        """Get tasks that are due to run."""
        now = datetime.now().isoformat()
        with self._connect() as conn:
            rows = conn.execute("""
                SELECT * FROM tasks 
                WHERE status = 'active' AND next_run <= ?
                ORDER BY next_run
            """, (now,)).fetchall()
            return [dict(row) for row in rows]
    
    def update_task_after_run(self, task_id: str, next_run: Optional[datetime],
                              last_result: str) -> None:
        """Update task after execution."""
        with self._connect() as conn:
            if next_run:
                conn.execute("""
                    UPDATE tasks 
                    SET next_run = ?, last_run = ?
                    WHERE id = ?
                """, (next_run.isoformat(), datetime.now().isoformat(), task_id))
            else:
                conn.execute("""
                    UPDATE tasks SET status = 'completed', last_run = ?
                    WHERE id = ?
                """, (datetime.now().isoformat(), task_id))
```

### 3.2 容器管理 (core/container.py)

```python
"""
Docker container management for secure agent execution.
"""

import docker
import json
import uuid
from datetime import datetime
from typing import Optional, Callable
from pathlib import Path


class ContainerManager:
    """Manages Docker containers for agent execution."""
    
    def __init__(self, workspace: Path):
        self.client = docker.from_env()
        self.workspace = workspace
        self.image = "miniclaw-agent:latest"
        self._ensure_image()
    
    def _ensure_image(self):
        """Build agent image if not exists."""
        try:
            self.client.images.get(self.image)
        except docker.errors.ImageNotFound:
            # Build from container/Dockerfile
            dockerfile_path = Path(__file__).parent.parent / "container"
            self.client.images.build(
                path=str(dockerfile_path),
                tag=self.image
            )
    
    async def run_agent(
        self,
        session_id: str,
        prompt: str,
        context_messages: list,
        on_output: Optional[Callable[[str], None]] = None,
        timeout: int = 300
    ) -> dict:
        """
        Run agent in isolated container.
        
        Args:
            session_id: Unique session identifier
            prompt: User prompt to process
            context_messages: Previous messages for context
            on_output: Callback for streaming output
            timeout: Maximum execution time in seconds
        
        Returns:
            {"status": "success"|"error", "response": str, "error": str}
        """
        # Prepare container input
        container_input = {
            "session_id": session_id,
            "prompt": prompt,
            "context": context_messages,
            "config": {
                "model": "claude-3-5-sonnet-20241022",
                "max_tokens": 4096
            }
        }
        
        # Prepare mounts
        session_workspace = self.workspace / "sessions" / session_id
        session_workspace.mkdir(parents=True, exist_ok=True)
        
        mounts = {
            # Workspace (read-write)
            str(session_workspace): {"bind": "/workspace", "mode": "rw"},
            
            # Memory file (read-only)
            str(self.workspace / "memory.md"): {
                "bind": "/workspace/memory.md", 
                "mode": "ro"
            }
        }
        
        # Environment variables
        env = {
            "ANTHROPIC_API_KEY": "",  # Will be injected via secret
        }
        
        container_name = f"miniclaw-{session_id.replace(':', '-')}-{uuid.uuid4().hex[:8]}"
        
        try:
            # Run container
            container = self.client.containers.run(
                self.image,
                name=container_name,
                environment=env,
                volumes=mounts,
                network_mode="bridge",
                stdin_open=True,
                detach=True,
                mem_limit="512m",
                cpu_quota=100000,  # 1 CPU core
            )
            
            # Send input
            container_stdin = container.attach_socket(params={'stdin': 1, 'stream': 1})
            container_stdin._sock.send(json.dumps(container_input).encode())
            container_stdin._sock.close()
            
            # Wait for completion with timeout
            result = container.wait(timeout=timeout)
            
            # Get logs
            logs = container.logs(stdout=True, stderr=True).decode()
            
            # Cleanup
            container.remove(force=True)
            
            # Parse output
            try:
                output_lines = logs.strip().split('\n')
                last_line = output_lines[-1]
                output = json.loads(last_line)
                return output
            except (json.JSONDecodeError, IndexError):
                return {
                    "status": "error",
                    "response": "",
                    "error": f"Failed to parse container output: {logs[-500:]}"
                }
                
        except docker.errors.ContainerError as e:
            return {
                "status": "error", 
                "response": "",
                "error": f"Container error: {e}"
            }
        except Exception as e:
            return {
                "status": "error",
                "response": "", 
                "error": f"Execution error: {e}"
            }
    
    def cleanup_orphans(self):
        """Remove orphaned containers from previous runs."""
        for container in self.client.containers.list(all=True):
            if container.name.startswith("miniclaw-"):
                try:
                    container.remove(force=True)
                except:
                    pass
```

### 3.3 微信通道 (channels/wechat.py)

```python
"""
WeChat channel using itchat-uos (Unofficial OS protocol).
Supports both personal WeChat and group chats.
"""

import asyncio
import uuid
from datetime import datetime
from typing import Callable

import itchat
from itchat.content import TEXT, PICTURE, RECORDING

from .base import BaseChannel


class WeChatChannel(BaseChannel):
    """WeChat channel implementation."""
    
    name = "wechat"
    
    def __init__(self, config: dict):
        super().__init__(config)
        self.qr_callback = config.get("qr_callback")
        self.allowed_groups = config.get("allowed_groups", [])  # 白名单
        self.running = False
    
    async def start(self, on_message: Callable):
        """Start WeChat client."""
        self.on_message = on_message
        
        # Configure itchat
        itchat.auto_login(
            hotReload=True,
            qrCallback=self._handle_qr,
            loginCallback=self._on_login
        )
        
        # Register message handlers
        @itchat.msg_register(TEXT, isGroupChat=True)
        def handle_group_text(msg):
            asyncio.create_task(self._handle_message(msg, is_group=True))
        
        @itchat.msg_register(TEXT, isGroupChat=False)
        def handle_private_text(msg):
            asyncio.create_task(self._handle_message(msg, is_group=False))
        
        self.running = True
        
        # Run in thread pool (itchat is blocking)
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, itchat.run)
    
    def _handle_qr(self, uuid, status, qrcode):
        """Handle QR code for login."""
        if status == '0':
            # Save QR code
            with open('wechat_qr.png', 'wb') as f:
                f.write(qrcode)
            print("[WeChat] QR code saved to wechat_qr.png, please scan")
    
    def _on_login(self):
        """Called after successful login."""
        print("[WeChat] Login successful")
    
    async def _handle_message(self, msg: dict, is_group: bool):
        """Process incoming WeChat message."""
        # Extract message info
        from_user = msg.get('FromUserName', '')
        actual_sender = msg.get('ActualNickName', msg.get('NickName', ''))
        content = msg.get('Content', '')
        msg_id = msg.get('MsgId', str(uuid.uuid4()))
        
        # Skip messages from self
        if msg.get('IsAt') is False and msg.get('FromUserName') == itchat.get_friends()[0]['UserName']:
            return
        
        # Check group whitelist
        if is_group and self.allowed_groups:
            group_name = msg.get('User', {}).get('NickName', '')
            if group_name not in self.allowed_groups:
                return
        
        # Check for @ mention in groups
        if is_group and not content.startswith('@'):
            return  # Only respond to @ mentions in groups
        
        # Clean content (remove @ mention)
        if is_group:
            content = content.split(' ', 1)[-1] if ' ' in content else content
        
        # Create message object
        message = {
            "id": msg_id,
            "channel": "wechat",
            "chat_id": from_user,
            "sender_id": actual_sender,
            "sender_name": actual_sender,
            "content": content,
            "timestamp": datetime.now(),
            "is_from_me": False,
            "raw": msg
        }
        
        # Process through agent
        response = await self.on_message(message)
        
        # Send response
        if response:
            itchat.send(response, toUserName=from_user)
    
    async def stop(self):
        """Logout and cleanup."""
        self.running = False
        itchat.logout()
```

### 3.4 飞书通道 (channels/feishu.py)

```python
"""
Feishu (Lark) channel using official SDK.
Supports bot mentions and group chats.
"""

import asyncio
import uuid
from datetime import datetime
from typing import Callable

import lark_oapi as lark
from lark_oapi.api.im.v1 import P2ImMessageReceiveV1, ReplyMessageRequest, ReplyMessageRequestBody

from .base import BaseChannel


class FeishuChannel(BaseChannel):
    """Feishu channel implementation."""
    
    name = "feishu"
    
    def __init__(self, config: dict):
        super().__init__(config)
        self.app_id = config["app_id"]
        self.app_secret = config["app_secret"]
        self.encrypt_key = config.get("encrypt_key", "")
        self.verification_token = config.get("verification_token", "")
        self.allowed_users = config.get("allowed_users", [])
        self.bot_name = config.get("bot_name", "MiniClaw")
        self.client = None
    
    async def start(self, on_message: Callable):
        """Start Feishu event receiver."""
        self.on_message = on_message
        
        # Create client
        self.client = lark.Client.builder() \
            .app_id(self.app_id) \
            .app_secret(self.app_secret) \
            .build()
        
        # Event handler
        def handle_message(data: P2ImMessageReceiveV1):
            asyncio.create_task(self._handle_event(data))
        
        # Create websocket client
        ws_client = lark.WebsocketClient.builder() \
            .app_id(self.app_id) \
            .app_secret(self.app_secret) \
            .event_handler(handle_message) \
            .build()
        
        # Start receiving events
        ws_client.start()
    
    async def _handle_event(self, data: P2ImMessageReceiveV1):
        """Handle Feishu message event."""
        message = data.event.message
        sender = data.event.sender
        
        # Skip messages from self
        if sender.sender_type == "bot":
            return
        
        # Check user whitelist
        if self.allowed_users and sender.sender_id.open_id not in self.allowed_users:
            return
        
        # Extract content
        content = json.loads(message.content)
        text = content.get("text", "")
        
        # Check for @ mention in groups
        chat_type = message.chat_type  # "p2p" or "group"
        if chat_type == "group":
            # Check if bot is mentioned
            mentions = message.mentions or []
            bot_mentioned = any(
                m.key == self.bot_name or m.id.open_id == self.bot_id
                for m in mentions
            )
            if not bot_mentioned:
                return
            
            # Remove @ mention from content
            for mention in mentions:
                text = text.replace(f"@{mention.name}", "").strip()
        
        # Create message object
        msg_obj = {
            "id": message.message_id,
            "channel": "feishu",
            "chat_id": message.chat_id,
            "sender_id": sender.sender_id.open_id,
            "sender_name": sender.sender_id.name,
            "content": text,
            "timestamp": datetime.fromtimestamp(int(message.create_time) / 1000),
            "is_from_me": False
        }
        
        # Process
        response = await self.on_message(msg_obj)
        
        # Reply
        if response:
            await self._reply_message(message.message_id, response)
    
    async def _reply_message(self, message_id: str, content: str):
        """Reply to a message."""
        request = ReplyMessageRequest.builder() \
            .message_id(message_id) \
            .request_body(ReplyMessageRequestBody.builder()
                .content(json.dumps({"text": content}))
                .msg_type("text")
                .build()
            ).build()
        
        response = self.client.im.v1.message.reply(request)
        
        if not response.success():
            print(f"[Feishu] Failed to send reply: {response.msg}")
```

### 3.5 Agent 核心 (core/agent.py)

```python
"""
Agent orchestration - coordinates channels, database, and containers.
"""

import asyncio
import json
from datetime import datetime
from typing import Optional
from pathlib import Path

from .database import Database, Message
from .container import ContainerManager


class AgentOrchestrator:
    """Main agent orchestrator."""
    
    def __init__(self, config: dict):
        self.config = config
        self.db = Database(config.get("db_path", "data/miniclaw.db"))
        self.container_mgr = ContainerManager(Path(config["workspace"]))
        self.channels = {}
        self.running = False
        
        # Last processed timestamps per session
        self.last_processed: dict[str, datetime] = {}
    
    def register_channel(self, name: str, channel):
        """Register a channel."""
        self.channels[name] = channel
    
    async def start(self):
        """Start all channels and message processing."""
        self.running = True
        
        # Start channels
        for name, channel in self.channels.items():
            asyncio.create_task(channel.start(self._handle_message))
            print(f"[Agent] Started channel: {name}")
        
        # Start task scheduler
        asyncio.create_task(self._scheduler_loop())
        
        # Keep running
        while self.running:
            await asyncio.sleep(1)
    
    async def _handle_message(self, msg: dict) -> str:
        """
        Handle incoming message from any channel.
        
        Flow:
        1. Save to database
        2. Get or create session
        3. Get context messages
        4. Run container agent
        5. Return response
        """
        # Convert to Message object
        message = Message(
            id=msg["id"],
            channel=msg["channel"],
            chat_id=msg["chat_id"],
            sender_id=msg["sender_id"],
            sender_name=msg["sender_name"],
            content=msg["content"],
            timestamp=msg.get("timestamp", datetime.now()),
            is_from_me=False
        )
        
        # Save to database
        self.db.save_message(message)
        
        # Get or create session
        session = self.db.get_or_create_session(
            msg["channel"], 
            msg["chat_id"],
            msg.get("group_name", "")
        )
        
        # Get context (recent messages)
        context_messages = self.db.get_recent_messages(
            msg["channel"], 
            msg["chat_id"],
            limit=20
        )
        
        # Format for LLM
        formatted_context = self._format_context(context_messages)
        
        # Run in container
        result = await self.container_mgr.run_agent(
            session_id=session.id,
            prompt=msg["content"],
            context_messages=formatted_context,
            timeout=self.config.get("timeout", 300)
        )
        
        # Save response to database
        if result["status"] == "success":
            response_msg = Message(
                id=f"resp-{msg['id']}",
                channel=msg["channel"],
                chat_id=msg["chat_id"],
                sender_id="bot",
                sender_name="MiniClaw",
                content=result["response"],
                timestamp=datetime.now(),
                is_from_me=True,
                is_bot_message=True
            )
            self.db.save_message(response_msg)
            
            return result["response"]
        else:
            error_msg = f"Sorry, I encountered an error: {result.get('error', 'Unknown error')}"
            return error_msg
    
    def _format_context(self, messages: list[Message]) -> list[dict]:
        """Format messages for LLM context."""
        return [
            {
                "role": "user" if not m.is_from_me else "assistant",
                "content": f"[{m.sender_name}] {m.content}",
                "timestamp": m.timestamp.isoformat()
            }
            for m in messages
        ]
    
    async def _scheduler_loop(self):
        """Background loop for scheduled tasks."""
        while self.running:
            try:
                # Get due tasks
                due_tasks = self.db.get_due_tasks()
                
                for task in due_tasks:
                    # Run task in container
                    result = await self.container_mgr.run_agent(
                        session_id=task["session_id"],
                        prompt=task["prompt"],
                        context_messages=[],
                        timeout=300
                    )
                    
                    # Update task
                    next_run = self._compute_next_run(task)
                    self.db.update_task_after_run(
                        task["id"], 
                        next_run,
                        result.get("response", "")[:500]
                    )
                    
                    # Send result if successful
                    if result["status"] == "success":
                        # Parse session_id to get channel and chat_id
                        channel, chat_id = task["session_id"].split(":", 1)
                        if channel in self.channels:
                            # TODO: Send via channel
                            pass
                
                await asyncio.sleep(60)  # Check every minute
                
            except Exception as e:
                print(f"[Scheduler] Error: {e}")
                await asyncio.sleep(60)
    
    def _compute_next_run(self, task: dict) -> Optional[datetime]:
        """Compute next run time for a task."""
        from croniter import croniter
        
        if task["schedule_type"] == "once":
            return None
        elif task["schedule_type"] == "interval":
            seconds = int(task["schedule_value"])
            return datetime.now() + datetime.timedelta(seconds=seconds)
        elif task["schedule_type"] == "cron":
            cron = croniter(task["schedule_value"], datetime.now())
            return cron.get_next(datetime)
        return None
    
    async def stop(self):
        """Stop all channels."""
        self.running = False
        for channel in self.channels.values():
            await channel.stop()
```

### 3.6 容器内 Agent (container/runner.py)

```python
#!/usr/bin/env python3
"""
Agent runner - runs inside Docker container.
Receives input via stdin, outputs via stdout.
"""

import json
import os
import sys
from pathlib import Path

import anthropic


class ContainerAgent:
    """Agent that runs inside container."""
    
    def __init__(self):
        self.client = anthropic.Anthropic(
            api_key=os.getenv("ANTHROPIC_API_KEY")
        )
        self.workspace = Path("/workspace")
    
    def run(self, input_data: dict) -> dict:
        """Process input and return response."""
        try:
            prompt = input_data["prompt"]
            context = input_data.get("context", [])
            config = input_data.get("config", {})
            
            # Build messages
            messages = []
            
            # Add system prompt with memory
            memory_file = self.workspace / "memory.md"
            memory = ""
            if memory_file.exists():
                memory = memory_file.read_text()
            
            system_prompt = f"""You are MiniClaw, a helpful AI assistant.

<memory>
{memory}
</memory>

You have access to tools. Use them when needed.
Always respond in the same language as the user's message.
"""
            
            # Add context messages
            for ctx in context:
                messages.append({
                    "role": ctx["role"],
                    "content": ctx["content"]
                })
            
            # Add current prompt
            messages.append({"role": "user", "content": prompt})
            
            # Call LLM with tools
            response = self.client.messages.create(
                model=config.get("model", "claude-3-5-sonnet-20241022"),
                max_tokens=config.get("max_tokens", 4096),
                system=system_prompt,
                messages=messages,
                tools=self._get_tools()
            )
            
            # Handle tool calls
            while response.stop_reason == "tool_use":
                tool_results = []
                
                for block in response.content:
                    if block.type == "tool_use":
                        result = self._execute_tool(block.name, block.input)
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": result
                        })
                
                # Continue conversation with tool results
                messages.append({
                    "role": "assistant",
                    "content": [b.model_dump() for b in response.content]
                })
                messages.append({
                    "role": "user",
                    "content": tool_results
                })
                
                response = self.client.messages.create(
                    model=config.get("model", "claude-3-5-sonnet-20241022"),
                    max_tokens=config.get("max_tokens", 4096),
                    system=system_prompt,
                    messages=messages,
                    tools=self._get_tools()
                )
            
            # Extract final text
            text_content = ""
            for block in response.content:
                if block.type == "text":
                    text_content += block.text
            
            return {
                "status": "success",
                "response": text_content,
                "error": ""
            }
            
        except Exception as e:
            return {
                "status": "error",
                "response": "",
                "error": str(e)
            }
    
    def _get_tools(self) -> list:
        """Get available tools."""
        return [
            {
                "name": "read_file",
                "description": "Read a file from the workspace",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"}
                    },
                    "required": ["path"]
                }
            },
            {
                "name": "write_file",
                "description": "Write content to a file",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "content": {"type": "string"}
                    },
                    "required": ["path", "content"]
                }
            },
            {
                "name": "list_dir",
                "description": "List files in a directory",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"}
                    }
                }
            },
            {
                "name": "web_search",
                "description": "Search the web",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"}
                    },
                    "required": ["query"]
                }
            }
        ]
    
    def _execute_tool(self, name: str, input_data: dict) -> str:
        """Execute a tool."""
        try:
            if name == "read_file":
                path = self.workspace / input_data["path"]
                # Security: ensure within workspace
                if not str(path.resolve()).startswith(str(self.workspace.resolve())):
                    return "Error: Path outside workspace"
                return path.read_text()
            
            elif name == "write_file":
                path = self.workspace / input_data["path"]
                if not str(path.resolve()).startswith(str(self.workspace.resolve())):
                    return "Error: Path outside workspace"
                path.write_text(input_data["content"])
                return f"File written: {input_data['path']}"
            
            elif name == "list_dir":
                path = self.workspace / input_data.get("path", ".")
                files = os.listdir(path)
                return "\n".join(files)
            
            elif name == "web_search":
                # Simple DuckDuckGo search
                import urllib.request
                import urllib.parse
                query = urllib.parse.quote(input_data["query"])
                url = f"https://html.duckduckgo.com/html/?q={query}"
                req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    return resp.read().decode()[:2000]
            
            else:
                return f"Error: Unknown tool {name}"
                
        except Exception as e:
            return f"Error: {e}"


def main():
    """Main entry point - read from stdin, write to stdout."""
    # Read input
    input_text = sys.stdin.read()
    input_data = json.loads(input_text)
    
    # Run agent
    agent = ContainerAgent()
    result = agent.run(input_data)
    
    # Output result as JSON
    print(json.dumps(result))


if __name__ == "__main__":
    main()
```

### 3.7 Dockerfile (container/Dockerfile)

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install dependencies
RUN pip install --no-cache-dir anthropic

# Copy runner
COPY runner.py /app/runner.py

# Create workspace
RUN mkdir -p /workspace

# Run as non-root
RUN useradd -m -u 1000 agent && chown -R agent:agent /workspace
USER agent

WORKDIR /workspace

# Entry point
ENTRYPOINT ["python", "/app/runner.py"]
```

### 3.8 主入口 (miniclaw.py)

```python
#!/usr/bin/env python3
"""
MiniClaw - Minimal AI Agent with Container Isolation

Usage:
    python miniclaw.py --config config.py
"""

import argparse
import asyncio
import importlib.util
import sys
from pathlib import Path

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent))

from core.agent import AgentOrchestrator
from channels.wechat import WeChatChannel
from channels.feishu import FeishuChannel


async def main():
    parser = argparse.ArgumentParser(description="MiniClaw Agent")
    parser.add_argument("--config", default="config.py", help="Config file path")
    args = parser.parse_args()
    
    # Load config
    config = load_config(args.config)
    
    # Create orchestrator
    agent = AgentOrchestrator(config)
    
    # Register channels based on config
    if "wechat" in config.get("channels", []):
        wechat_config = config.get("wechat", {})
        agent.register_channel("wechat", WeChatChannel(wechat_config))
    
    if "feishu" in config.get("channels", []):
        feishu_config = config.get("feishu", {})
        agent.register_channel("feishu", FeishuChannel(feishu_config))
    
    # Start
    print("[MiniClaw] Starting...")
    try:
        await agent.start()
    except KeyboardInterrupt:
        print("\n[MiniClaw] Stopping...")
        await agent.stop()


def load_config(path: str) -> dict:
    """Load config from Python file."""
    spec = importlib.util.spec_from_file_location("config", path)
    config_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(config_module)
    
    # Extract CONFIG dict
    if hasattr(config_module, "CONFIG"):
        return config_module.CONFIG
    else:
        raise ValueError(f"Config file {path} must define CONFIG dict")


if __name__ == "__main__":
    asyncio.run(main())
```

### 3.9 配置文件示例 (config.py)

```python
"""
MiniClaw Configuration

Copy this file and customize for your setup.
"""

import os

CONFIG = {
    # Workspace for sessions and files
    "workspace": "./data",
    "db_path": "./data/miniclaw.db",
    
    # LLM Configuration
    "llm": {
        "model": "claude-3-5-sonnet-20241022",
        "api_key": os.getenv("ANTHROPIC_API_KEY", ""),
        "timeout": 300,  # seconds
    },
    
    # Enable channels
    "channels": ["wechat"],  # or ["feishu"] or ["wechat", "feishu"]
    
    # WeChat Configuration
    "wechat": {
        # Scan QR code to login
        # No token needed for itchat-uos
        
        # Optional: whitelist groups to respond in
        "allowed_groups": [
            # "Family Group",
            # "Work Team",
        ],
    },
    
    # Feishu Configuration  
    "feishu": {
        "app_id": os.getenv("FEISHU_APP_ID", ""),
        "app_secret": os.getenv("FEISHU_APP_SECRET", ""),
        "encrypt_key": os.getenv("FEISHU_ENCRYPT_KEY", ""),
        "verification_token": os.getenv("FEISHU_VERIFICATION_TOKEN", ""),
        
        # Optional: whitelist users
        "allowed_users": [
            # "ou_xxxxxxxxxxxxxxxx",  # Open ID
        ],
        "bot_name": "MiniClaw",
    },
}
```

---

## 4. 与 NanoClaw/NanoBot 的对比

| 特性 | NanoClaw | NanoBot | MiniClaw V2 |
|------|----------|---------|-------------|
| **语言** | TypeScript | Python | Python |
| **存储** | SQLite | JSONL | SQLite |
| **容器隔离** | ✅ Docker | ❌ | ✅ Docker |
| **微信支持** | ❌ | ✅ | ✅ |
| **飞书支持** | ❌ | ✅ | ✅ |
| **代码量** | ~6,000 | ~12,000 | ~5,000 |
| **架构** | 同步轮询 | 纯异步 | 混合（异步+容器） |
| **LLM** | Claude only | 20+ Providers | Claude + OpenAI |

---

## 5. 安装和使用

### 5.1 安装

```bash
# 1. Clone
git clone https://github.com/user/miniclaw.git
cd miniclaw

# 2. Install dependencies
pip install -r requirements.txt

# 3. Setup Docker
# Ensure Docker is installed and running

# 4. Configure
cp config.example.py config.py
# Edit config.py with your API keys

# 5. Run
python miniclaw.py
```

### 5.2 requirements.txt

```
# Core
anthropic>=0.18.0
docker>=7.0.0
aiosqlite>=0.19.0

# Channels
itchat-uos>=1.5.0
lark-oapi>=1.0.0

# Utils
croniter>=2.0.0
```

---

## 6. 代码量估计

```
core/
  database.py      ~300 lines
  container.py     ~200 lines  
  agent.py         ~250 lines
  config.py        ~50 lines

channels/
  base.py          ~50 lines
  wechat.py        ~150 lines
  feishu.py        ~180 lines

container/
  runner.py        ~200 lines
  Dockerfile       ~20 lines

miniclaw.py        ~80 lines
config.py          ~50 lines

─────────────────────────────────
Total             ~1530 lines (核心)
                    ~2000 lines (含测试和文档)
```

---

## 7. 安全考虑

1. **容器隔离**
   - Agent 代码在容器内运行
   - 容器只挂载会话目录（read-write）和记忆文件（read-only）
   - 资源限制：512MB 内存，1 CPU
   - 超时自动终止

2. **文件系统安全**
   - 容器内工具检查路径是否在 `/workspace` 内
   - 主机进程不执行用户代码

3. **API 密钥安全**
   - 通过环境变量注入容器
   - 不存储在数据库中

4. **通道权限**
   - 支持群组/用户白名单
   - 群内需要 @ 机器人才响应
