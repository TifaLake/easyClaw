"""
Agent Orchestrator - coordinates channels, database, containers, and providers.
"""

import asyncio
import json
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from pathlib import Path

from .database import Database, Message
from .container import ContainerManager
from .providers import ProviderManager, LLMResponse
from .memory import MemoryConsolidator, SimpleMemoryManager
from .heartbeat import HeartbeatService


class AgentOrchestrator:
    """Main agent orchestrator."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.workspace = Path(config.get("workspace", "./data"))
        self.workspace.mkdir(parents=True, exist_ok=True)
        
        # Initialize components
        self.db = Database(str(self.workspace / "miniclaw.db"))
        self.container_mgr = ContainerManager(self.workspace)
        self.provider_mgr = ProviderManager()
        
        # Channels
        self.channels: Dict[str, Any] = {}
        self._running = False
        
        # Model configuration
        self.default_model = config.get("model", "claude-3-5-sonnet-20241022")
        self.default_provider = config.get("provider", "anthropic")
        self.fallback_providers = config.get("fallback_providers", [])
        
        # Register providers from config
        self._setup_providers()
        
        # Memory consolidation
        self.memory = MemoryConsolidator(
            db=self.db,
            workspace=self.workspace,
            provider_manager=self.provider_mgr,
            threshold_tokens=config.get("memory_threshold", 30000)
        )
        self.simple_memory = SimpleMemoryManager(self.db)
        
        # Heartbeat service
        self.heartbeat = HeartbeatService(
            db=self.db,
            provider_manager=self.provider_mgr,
            container_manager=self.container_mgr,
            check_interval=config.get("heartbeat_interval", 300)
        )
        self.heartbeat.add_callback(self._on_heartbeat_result)
    
    def _setup_providers(self):
        """Setup LLM providers from config."""
        providers_config = self.config.get("providers", {})
        
        for name, cfg in providers_config.items():
            if cfg.get("api_key"):
                try:
                    self.provider_mgr.register_provider(
                        name=name,
                        api_key=cfg["api_key"],
                        api_base=cfg.get("api_base"),
                        extra_headers=cfg.get("extra_headers", {})
                    )
                    print(f"[Agent] Registered provider: {name}")
                except Exception as e:
                    print(f"[Agent] Failed to register provider {name}: {e}")
    
    def register_channel(self, name: str, channel) -> None:
        """Register a channel."""
        self.channels[name] = channel
        print(f"[Agent] Registered channel: {name}")
    
    async def start(self):
        """Start all channels and background tasks."""
        self._running = True
        
        # Ensure container image
        print("[Agent] Checking container image...")
        if not await self.container_mgr.ensure_image():
            print("[Agent] Warning: Container image not available")
        
        # Cleanup orphans
        removed = self.container_mgr.cleanup_orphans()
        if removed:
            print(f"[Agent] Cleaned up {removed} orphaned containers")
        
        # Start channels
        tasks = []
        for name, channel in self.channels.items():
            task = asyncio.create_task(channel.start(self._handle_message))
            tasks.append(task)
            print(f"[Agent] Started channel: {name}")
        
        # Start scheduler
        scheduler_task = asyncio.create_task(self._scheduler_loop())
        
        # Start heartbeat service
        heartbeat_task = asyncio.create_task(self.heartbeat.start())
        
        print("[Agent] Running. Press Ctrl+C to stop.")
        
        try:
            # Wait for all channels
            await asyncio.gather(*tasks)
        except asyncio.CancelledError:
            pass
        finally:
            self._running = False
            scheduler_task.cancel()
            heartbeat_task.cancel()
            try:
                await scheduler_task
                await heartbeat_task
            except asyncio.CancelledError:
                pass
    
    async def _handle_message(self, msg: Dict[str, Any]) -> str:
        """
        Handle incoming message from any channel.
        
        Args:
            msg: Message dict with channel, chat_id, sender_id, content, etc.
        
        Returns:
            Response text to send back
        """
        try:
            # Create Message object with media support
            message = Message(
                id=msg.get("id", f"msg-{datetime.now().timestamp()}"),
                channel=msg["channel"],
                chat_id=msg["chat_id"],
                sender_id=msg["sender_id"],
                sender_name=msg.get("sender_name", "Unknown"),
                content=msg["content"],
                timestamp=msg.get("timestamp", datetime.now()),
                is_from_me=False,
                media_type=msg.get("media_type"),
                media_url=msg.get("media_url"),
                media_text=msg.get("media_text")
            )
            
            # Save to database
            self.db.save_message(message)
            
            # Get or create session
            session = self.db.get_or_create_session(
                msg["channel"],
                msg["chat_id"],
                msg.get("group_name", msg.get("sender_name", ""))
            )
            
            # Check if memory consolidation is needed
            try:
                await self.memory.maybe_consolidate(session)
            except Exception as e:
                print(f"[Agent] Memory consolidation error: {e}")
            
            print(f"[Agent] Processing message from {session.name}: {message.content[:50]}...")
            
            # Get recent messages for context
            recent = self.db.get_recent_messages(
                msg["channel"],
                msg["chat_id"],
                limit=20
            )
            
            # Format context
            context = self._format_context(recent)
            
            # Get session config (may have per-session model settings)
            session_config = session.config
            model = session_config.get("model", self.default_model)
            provider = session_config.get("provider", self.default_provider)
            
            # Get provider config
            provider_config = self._get_model_config(provider)
            
            # Prepare media files if present
            media_files = []
            if message.media_type and message.media_url:
                media_files.append({
                    "type": message.media_type,
                    "path": message.media_url
                })
            
            # Run in container
            result = await self.container_mgr.run_agent(
                session_id=session.id,
                prompt=message.content,
                context_messages=context,
                model_config={
                    "provider": provider,
                    "model": model,
                    **provider_config
                },
                timeout=self.config.get("timeout", 300),
                media_files=media_files
            )
            
            # Log usage
            if result.get("tokens"):
                self.db.log_model_usage(
                    session_id=session.id,
                    model=model,
                    provider=provider,
                    input_tokens=result["tokens"].get("input", 0),
                    output_tokens=result["tokens"].get("output", 0)
                )
            
            # Handle result
            if result["status"] == "success":
                response_text = result["response"]
                
                # Save bot response
                bot_msg = Message(
                    id=f"resp-{message.id}",
                    channel=msg["channel"],
                    chat_id=msg["chat_id"],
                    sender_id="bot",
                    sender_name="MiniClaw",
                    content=response_text,
                    timestamp=datetime.now(),
                    is_from_me=True,
                    is_bot_message=True
                )
                self.db.save_message(bot_msg)
                
                return response_text
            else:
                error = result.get("error", "Unknown error")
                print(f"[Agent] Container error: {error}")
                return f"抱歉，处理消息时出错了: {error[:100]}"
                
        except Exception as e:
            print(f"[Agent] Error handling message: {e}")
            import traceback
            traceback.print_exc()
            return f"抱歉，出错了: {str(e)[:100]}"
    
    def _format_context(self, messages: List[Message]) -> List[Dict]:
        """Format messages for LLM context."""
        context = []
        for m in messages:
            role = "assistant" if m.is_from_me else "user"
            content = m.content
            
            # Add sender name for context
            if not m.is_from_me:
                content = f"[{m.sender_name}] {content}"
            
            context.append({
                "role": role,
                "content": content,
                "timestamp": m.timestamp.isoformat()
            })
        return context
    
    def _get_model_config(self, provider: str) -> Dict[str, Any]:
        """Get configuration for a provider."""
        providers = self.config.get("providers", {})
        cfg = providers.get(provider, {})
        
        return {
            "api_key": cfg.get("api_key", ""),
            "api_base": cfg.get("api_base", ""),
            "extra_headers": cfg.get("extra_headers", {}),
            "temperature": cfg.get("temperature", 0.7),
            "max_tokens": cfg.get("max_tokens", 4096),
        }
    
    async def _scheduler_loop(self):
        """Background loop for scheduled tasks."""
        while self._running:
            try:
                due_tasks = self.db.get_due_tasks()
                
                for task in due_tasks:
                    await self._run_task(task)
                
                await asyncio.sleep(60)  # Check every minute
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"[Scheduler] Error: {e}")
                await asyncio.sleep(60)
    
    async def _run_task(self, task: Dict[str, Any]):
        """Run a scheduled task."""
        print(f"[Scheduler] Running task: {task['id']}")
        
        try:
            session = self.db.get_session(task["session_id"])
            if not session:
                print(f"[Scheduler] Session not found: {task['session_id']}")
                return
            
            # Get model config
            session_config = session.config
            model = session_config.get("model", self.default_model)
            provider = session_config.get("provider", self.default_provider)
            provider_config = self._get_model_config(provider)
            
            # Run in container
            result = await self.container_mgr.run_agent(
                session_id=task["session_id"],
                prompt=task["prompt"],
                context_messages=[],
                model_config={
                    "provider": provider,
                    "model": model,
                    **provider_config
                },
                timeout=300
            )
            
            # Compute next run
            next_run = self._compute_next_run(task)
            
            # Update task
            self.db.update_task_after_run(
                task["id"],
                next_run,
                result.get("response", result.get("error", ""))[:500]
            )
            
            # Send result if successful
            if result["status"] == "success":
                channel_name = task["session_id"].split(":", 1)[0]
                channel = self.channels.get(channel_name)
                if channel:
                    chat_id = session.chat_id
                    await channel.send_message(chat_id, result["response"])
            
            print(f"[Scheduler] Task completed: {task['id']}")
            
        except Exception as e:
            print(f"[Scheduler] Task error: {e}")
            self.db.update_task_after_run(task["id"], None, f"Error: {e}")
    
    def _compute_next_run(self, task: Dict) -> Optional[datetime]:
        """Compute next run time for a task."""
        from croniter import croniter
        
        schedule_type = task["schedule_type"]
        schedule_value = task["schedule_value"]
        
        if schedule_type == "once":
            return None
        elif schedule_type == "interval":
            try:
                seconds = int(schedule_value)
                return datetime.now() + timedelta(seconds=seconds)
            except:
                return None
        elif schedule_type == "cron":
            try:
                cron = croniter(schedule_value, datetime.now())
                return cron.get_next(datetime)
            except:
                return None
        return None
    
    async def _on_heartbeat_result(self, session_id: str, result: str, task_name: str) -> None:
        """Handle heartbeat task results."""
        try:
            # Parse session_id to get channel and chat_id
            if ":" not in session_id:
                return
            
            channel_name, chat_id = session_id.split(":", 1)
            channel = self.channels.get(channel_name)
            
            if channel and result.strip():
                # Send heartbeat result to user
                prefix = f"💓 [{task_name}]\n"
                await channel.send_message(chat_id, prefix + result)
                
        except Exception as e:
            print(f"[Agent] Heartbeat callback error: {e}")
    
    async def stop(self):
        """Stop all channels and services."""
        print("[Agent] Stopping...")
        self._running = False
        
        # Stop heartbeat
        self.heartbeat.stop()
        
        # Stop channels
        for name, channel in self.channels.items():
            try:
                await channel.stop()
                print(f"[Agent] Stopped channel: {name}")
            except Exception as e:
                print(f"[Agent] Error stopping {name}: {e}")
    
    # ==================== Public API ====================
    
    async def send_message(self, channel: str, chat_id: str, content: str) -> bool:
        """Send a message through a channel."""
        ch = self.channels.get(channel)
        if ch:
            return await ch.send_message(chat_id, content)
        return False
    
    def get_stats(self) -> Dict[str, Any]:
        """Get usage statistics."""
        # This would query the database for stats
        return {
            "channels": list(self.channels.keys()),
            "providers": self.provider_mgr.list_configured(),
            "workspace": str(self.workspace),
        }
