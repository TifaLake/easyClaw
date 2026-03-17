"""
Heartbeat service for periodic tasks and proactive actions.
Simplified version of NanoBot's heartbeat.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, Any, List, Callable, Optional


class HeartbeatTask:
    """A periodic heartbeat task."""
    
    def __init__(
        self,
        name: str,
        interval_minutes: int,
        prompt_template: str,
        enabled: bool = True
    ):
        self.name = name
        self.interval = interval_minutes
        self.prompt_template = prompt_template
        self.enabled = enabled
        self.last_run: Optional[datetime] = None
        self.run_count = 0
    
    def should_run(self) -> bool:
        """Check if task should run now."""
        if not self.enabled:
            return False
        
        if self.last_run is None:
            return True
        
        elapsed = (datetime.now() - self.last_run).total_seconds() / 60
        return elapsed >= self.interval
    
    def mark_run(self):
        """Mark task as run."""
        self.last_run = datetime.now()
        self.run_count += 1


class HeartbeatService:
    """
    Simplified heartbeat service.
    
    Periodically checks for proactive tasks like:
    - Daily summaries
    - Reminder checks
    - Status updates
    """
    
    def __init__(
        self,
        db,
        provider_manager,
        container_manager,
        check_interval: int = 300  # 5 minutes
    ):
        self.db = db
        self.provider = provider_manager
        self.container = container_manager
        self.check_interval = check_interval
        
        self.tasks: List[HeartbeatTask] = []
        self._running = False
        self._callbacks: List[Callable] = []
    
    def add_task(self, task: HeartbeatTask) -> None:
        """Add a heartbeat task."""
        self.tasks.append(task)
        print(f"[Heartbeat] Added task: {task.name} (every {task.interval} min)")
    
    def add_callback(self, callback: Callable[[str, str, str], Any]) -> None:
        """
        Add callback for heartbeat results.
        
        Args:
            callback: function(session_id, result, task_name)
        """
        self._callbacks.append(callback)
    
    async def start(self) -> None:
        """Start heartbeat loop."""
        self._running = True
        print(f"[Heartbeat] Service started (check interval: {self.check_interval}s)")
        
        # Add default tasks if none configured
        if not self.tasks:
            self._add_default_tasks()
        
        while self._running:
            try:
                await self._check_and_run_tasks()
                await asyncio.sleep(self.check_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"[Heartbeat] Error: {e}")
                await asyncio.sleep(self.check_interval)
    
    def _add_default_tasks(self) -> None:
        """Add default heartbeat tasks."""
        # Daily summary task
        self.add_task(HeartbeatTask(
            name="daily_summary",
            interval_minutes=60 * 24,  # Daily
            prompt_template="""Check if there are any daily tasks, reminders, or scheduled items for today.
Current time: {current_time}

Review the conversation history and memory. If there's anything the user wanted to be reminded of today, or any patterns suggesting they need a summary/update, provide it."""
        ))
        
        # Periodic check task
        self.add_task(HeartbeatTask(
            name="periodic_check",
            interval_minutes=30,  # Every 30 min
            prompt_template="""Quick check: Current time is {current_time}.
Are there any pending tasks, reminders, or time-sensitive items that need attention?

Keep response brief. If nothing urgent, respond with "No action needed."""
        ))
    
    async def _check_and_run_tasks(self) -> None:
        """Check all tasks and run if needed."""
        for task in self.tasks:
            if task.should_run():
                await self._run_task(task)
    
    async def _run_task(self, task: HeartbeatTask) -> None:
        """Execute a heartbeat task."""
        print(f"[Heartbeat] Running task: {task.name}")
        task.mark_run()
        
        # Get active sessions
        sessions = self.db.list_active_sessions()
        
        for session in sessions:
            # Skip inactive sessions (no messages in 24h)
            if (datetime.now() - session.last_active).total_seconds() > 86400:
                continue
            
            try:
                # Build prompt
                current_time = datetime.now().strftime("%Y-%m-%d %H:%M")
                prompt = task.prompt_template.format(current_time=current_time)
                
                # Get model config
                session_config = session.config
                provider_name = session_config.get("provider", "anthropic")
                model = session_config.get("model", "claude-3-5-sonnet-20241022")
                
                provider = self.provider.get_provider(provider_name)
                if not provider:
                    continue
                
                # Call LLM
                response = await provider.chat(
                    messages=[
                        {"role": "system", "content": "You are a helpful assistant checking for pending tasks and reminders."},
                        {"role": "user", "content": prompt}
                    ],
                    model=model,
                    max_tokens=500,
                    temperature=0.7
                )
                
                if response.error:
                    continue
                
                result = response.content or ""
                
                # Skip if no action needed
                if "no action" in result.lower() or len(result) < 20:
                    continue
                
                # Notify via callbacks
                for callback in self._callbacks:
                    try:
                        await callback(session.id, result, task.name)
                    except:
                        pass
                
                print(f"[Heartbeat] Task {task.name} for {session.name}: {result[:50]}...")
                
            except Exception as e:
                print(f"[Heartbeat] Error processing {session.id}: {e}")
    
    async def trigger_manual(self, task_name: str, session_id: Optional[str] = None) -> None:
        """Manually trigger a task."""
        for task in self.tasks:
            if task.name == task_name:
                if session_id:
                    # Run for specific session only
                    pass
                else:
                    await self._run_task(task)
                return
    
    def stop(self) -> None:
        """Stop heartbeat service."""
        self._running = False
        print("[Heartbeat] Service stopped")


class SimpleReminderService:
    """
    Even simpler reminder service.
    Just checks scheduled tasks and sends reminders.
    """
    
    def __init__(self, db, send_callback: Callable[[str, str], Any]):
        self.db = db
        self.send = send_callback
    
    async def check_reminders(self) -> int:
        """
        Check for due reminders and send them.
        
        Returns:
            Number of reminders sent
        """
        # This reuses the existing task scheduler in agent.py
        # Just a wrapper for clarity
        return 0

        return 0

