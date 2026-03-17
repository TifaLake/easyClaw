"""
SQLite database for message persistence and session management.
"""

import sqlite3
import json
import uuid
from datetime import datetime
from dataclasses import dataclass, asdict
from typing import Optional, List, Dict, Any
from contextlib import contextmanager
from pathlib import Path


@dataclass
class Message:
    """A message in the conversation."""
    id: str
    channel: str               # "wechat" | "feishu" | "telegram"
    chat_id: str               # 群 ID / 用户 ID
    sender_id: str             # 发送者 ID
    sender_name: str           # 发送者昵称
    content: str               # 消息内容
    timestamp: datetime
    is_from_me: bool = False
    is_bot_message: bool = False
    
    # Media support
    media_type: Optional[str] = None  # "image", "audio", "video", "file"
    media_url: Optional[str] = None   # URL or local path
    media_data: Optional[bytes] = None  # Binary data (if small)
    media_text: Optional[str] = None  # Transcribed text (for audio)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "channel": self.channel,
            "chat_id": self.chat_id,
            "sender_id": self.sender_id,
            "sender_name": self.sender_name,
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
            "is_from_me": self.is_from_me,
            "is_bot_message": self.is_bot_message,
            "media_type": self.media_type,
            "media_url": self.media_url,
            "media_text": self.media_text,
        }


@dataclass
class Session:
    """A conversation session (group or private chat)."""
    id: str                    # channel:chat_id
    name: str                  # 群组/用户名称
    channel: str               # 通道类型
    chat_id: str               # 原始聊天 ID
    created_at: datetime
    last_active: datetime
    message_count: int = 0
    is_active: bool = True
    config: Dict[str, Any] = None  # 容器配置、白名单等
    
    def __post_init__(self):
        if self.config is None:
            self.config = {}


class Database:
    """SQLite database manager for MiniClaw."""
    
    def __init__(self, db_path: str = "data/miniclaw.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
    
    def _init_db(self):
        """Initialize database schema."""
        with self._connect() as conn:
            conn.executescript("""
                -- Messages table
                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    channel TEXT NOT NULL,
                    chat_id TEXT NOT NULL,
                    sender_id TEXT NOT NULL,
                    sender_name TEXT,
                    content TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    is_from_me INTEGER DEFAULT 0,
                    is_bot_message INTEGER DEFAULT 0,
                    media_type TEXT,           -- image, audio, video, file
                    media_url TEXT,            -- URL or local path
                    media_text TEXT            -- Transcribed text
                );
                CREATE INDEX IF NOT EXISTS idx_messages_chat 
                    ON messages(channel, chat_id, timestamp);
                CREATE INDEX IF NOT EXISTS idx_messages_time 
                    ON messages(timestamp);
                
                -- Sessions table
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    channel TEXT NOT NULL,
                    chat_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    last_active TEXT NOT NULL,
                    message_count INTEGER DEFAULT 0,
                    is_active INTEGER DEFAULT 1,
                    config TEXT  -- JSON
                );
                CREATE INDEX IF NOT EXISTS idx_sessions_active 
                    ON sessions(is_active, last_active);
                
                -- Scheduled tasks table
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    prompt TEXT NOT NULL,
                    schedule_type TEXT,  -- 'once', 'interval', 'cron'
                    schedule_value TEXT,
                    next_run TEXT,
                    last_run TEXT,
                    last_result TEXT,
                    status TEXT DEFAULT 'active',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions(id)
                );
                CREATE INDEX IF NOT EXISTS idx_tasks_next_run 
                    ON tasks(next_run, status);
                
                -- System state table
                CREATE TABLE IF NOT EXISTS state (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                
                -- Model usage stats
                CREATE TABLE IF NOT EXISTS model_usage (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT,
                    model TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    input_tokens INTEGER DEFAULT 0,
                    output_tokens INTEGER DEFAULT 0,
                    timestamp TEXT NOT NULL
                );
            """)
    
    @contextmanager
    def _connect(self):
        """Get database connection with row factory."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            conn.close()
    
    # ==================== Message Operations ====================
    
    def save_message(self, msg: Message) -> None:
        """Save a message to database."""
        with self._connect() as conn:
            conn.execute("""
                INSERT INTO messages 
                (id, channel, chat_id, sender_id, sender_name, content, 
                 timestamp, is_from_me, is_bot_message, media_type, media_url, media_text)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                msg.id, msg.channel, msg.chat_id, msg.sender_id,
                msg.sender_name, msg.content, msg.timestamp.isoformat(),
                int(msg.is_from_me), int(msg.is_bot_message),
                msg.media_type, msg.media_url, msg.media_text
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
            sender_name=row['sender_name'] or '',
            content=row['content'],
            timestamp=datetime.fromisoformat(row['timestamp']),
            is_from_me=bool(row['is_from_me']),
            is_bot_message=bool(row['is_bot_message']),
            media_type=row['media_type'],
            media_url=row['media_url'],
            media_text=row['media_text']
        )
    
    # ==================== Session Operations ====================
    
    def get_or_create_session(
        self, 
        channel: str, 
        chat_id: str,
        name: str = ""
    ) -> Session:
        """Get existing session or create new one."""
        session_id = f"{channel}:{chat_id}"
        
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE id = ?", (session_id,)
            ).fetchone()
            
            if row:
                # Update last_active
                now = datetime.now()
                conn.execute(
                    "UPDATE sessions SET last_active = ?, message_count = message_count + 1 WHERE id = ?",
                    (now.isoformat(), session_id)
                )
                return Session(
                    id=row['id'],
                    name=row['name'],
                    channel=row['channel'],
                    chat_id=row['chat_id'],
                    created_at=datetime.fromisoformat(row['created_at']),
                    last_active=now,
                    message_count=row['message_count'] + 1,
                    is_active=bool(row['is_active']),
                    config=json.loads(row['config'] or '{}')
                )
            
            # Create new session
            now = datetime.now()
            conn.execute("""
                INSERT INTO sessions (id, name, channel, chat_id, created_at, last_active, config)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (session_id, name or chat_id, channel, chat_id, 
                  now.isoformat(), now.isoformat(), '{}'))
            
            return Session(
                id=session_id,
                name=name or chat_id,
                channel=channel,
                chat_id=chat_id,
                created_at=now,
                last_active=now,
                message_count=0,
                is_active=True,
                config={}
            )
    
    def get_session(self, session_id: str) -> Optional[Session]:
        """Get session by ID."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE id = ?", (session_id,)
            ).fetchone()
            
            if row:
                return Session(
                    id=row['id'],
                    name=row['name'],
                    channel=row['channel'],
                    chat_id=row['chat_id'],
                    created_at=datetime.fromisoformat(row['created_at']),
                    last_active=datetime.fromisoformat(row['last_active']),
                    message_count=row['message_count'],
                    is_active=bool(row['is_active']),
                    config=json.loads(row['config'] or '{}')
                )
            return None
    
    def list_active_sessions(self) -> List[Session]:
        """List all active sessions."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM sessions WHERE is_active = 1 ORDER BY last_active DESC"
            ).fetchall()
            return [Session(
                id=row['id'],
                name=row['name'],
                channel=row['channel'],
                chat_id=row['chat_id'],
                created_at=datetime.fromisoformat(row['created_at']),
                last_active=datetime.fromisoformat(row['last_active']),
                message_count=row['message_count'],
                is_active=bool(row['is_active']),
                config=json.loads(row['config'] or '{}')
            ) for row in rows]
    
    def update_session_config(self, session_id: str, config: Dict[str, Any]) -> None:
        """Update session configuration."""
        with self._connect() as conn:
            conn.execute(
                "UPDATE sessions SET config = ? WHERE id = ?",
                (json.dumps(config), session_id)
            )
    
    # ==================== Task Operations ====================
    
    def save_task(
        self, 
        task_id: str, 
        session_id: str, 
        prompt: str,
        schedule_type: str, 
        schedule_value: str, 
        next_run: datetime
    ) -> None:
        """Save a scheduled task."""
        with self._connect() as conn:
            conn.execute("""
                INSERT INTO tasks 
                (id, session_id, prompt, schedule_type, schedule_value, next_run, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (task_id, session_id, prompt, schedule_type, schedule_value,
                  next_run.isoformat(), datetime.now().isoformat()))
    
    def get_due_tasks(self) -> List[Dict[str, Any]]:
        """Get tasks that are due to run."""
        now = datetime.now().isoformat()
        with self._connect() as conn:
            rows = conn.execute("""
                SELECT * FROM tasks 
                WHERE status = 'active' AND next_run <= ?
                ORDER BY next_run
            """, (now,)).fetchall()
            return [dict(row) for row in rows]
    
    def update_task_after_run(
        self, 
        task_id: str, 
        next_run: Optional[datetime],
        last_result: str
    ) -> None:
        """Update task after execution."""
        with self._connect() as conn:
            if next_run:
                conn.execute("""
                    UPDATE tasks 
                    SET next_run = ?, last_run = ?, last_result = ?
                    WHERE id = ?
                """, (next_run.isoformat(), datetime.now().isoformat(), last_result, task_id))
            else:
                conn.execute("""
                    UPDATE tasks SET status = 'completed', last_run = ?, last_result = ?
                    WHERE id = ?
                """, (datetime.now().isoformat(), last_result, task_id))
    
    def list_session_tasks(self, session_id: str) -> List[Dict[str, Any]]:
        """List all tasks for a session."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM tasks WHERE session_id = ? ORDER BY created_at DESC",
                (session_id,)
            ).fetchall()
            return [dict(row) for row in rows]
    
    def pause_task(self, task_id: str) -> None:
        """Pause a task."""
        with self._connect() as conn:
            conn.execute(
                "UPDATE tasks SET status = 'paused' WHERE id = ?",
                (task_id,)
            )
    
    def resume_task(self, task_id: str, next_run: datetime) -> None:
        """Resume a paused task."""
        with self._connect() as conn:
            conn.execute(
                "UPDATE tasks SET status = 'active', next_run = ? WHERE id = ?",
                (next_run.isoformat(), task_id)
            )
    
    def delete_task(self, task_id: str) -> None:
        """Delete a task."""
        with self._connect() as conn:
            conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    
    # ==================== State Operations ====================
    
    def get_state(self, key: str, default: str = "") -> str:
        """Get system state."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT value FROM state WHERE key = ?", (key,)
            ).fetchone()
            return row['value'] if row else default
    
    def set_state(self, key: str, value: str) -> None:
        """Set system state."""
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO state (key, value, updated_at) VALUES (?, ?, ?)
                   ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at""",
                (key, value, datetime.now().isoformat())
            )
    
    # ==================== Stats Operations ====================
    
    def log_model_usage(
        self, 
        session_id: str, 
        model: str, 
        provider: str,
        input_tokens: int, 
        output_tokens: int
    ) -> None:
        """Log model usage for stats."""
        with self._connect() as conn:
            conn.execute("""
                INSERT INTO model_usage 
                (session_id, model, provider, input_tokens, output_tokens, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (session_id, model, provider, input_tokens, output_tokens,
                  datetime.now().isoformat()))
