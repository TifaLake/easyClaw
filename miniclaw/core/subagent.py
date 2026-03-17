"""
Subagent support for parallel task execution.

Similar to NanoBot's subagent system, allows spawning multiple
agents to work on different parts of a task in parallel.
"""

import asyncio
import uuid
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass
from datetime import datetime


@dataclass
class SubagentTask:
    """A task for a subagent."""
    id: str
    name: str
    description: str
    prompt: str
    status: str = "pending"  # pending, running, completed, failed
    result: str = ""
    error: str = ""
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class Subagent:
    """A lightweight subagent for parallel execution."""
    
    def __init__(self, task: SubagentTask, model_config: Dict[str, Any]):
        self.task = task
        self.model_config = model_config
        self._cancelled = False
    
    async def run(self, provider_manager, callback: Optional[Callable] = None) -> str:
        """Execute the subagent task."""
        self.task.status = "running"
        self.task.started_at = datetime.now()
        
        try:
            # Get provider
            provider = provider_manager.get_provider(self.model_config["provider"])
            if not provider:
                raise ValueError(f"Provider not found: {self.model_config['provider']}")
            
            # Call LLM
            response = await provider.chat(
                messages=[
                    {"role": "system", "content": "You are a specialized subagent. Focus on your specific task."},
                    {"role": "user", "content": self.task.prompt}
                ],
                model=self.model_config["model"],
                temperature=self.model_config.get("temperature", 0.7),
                max_tokens=self.model_config.get("max_tokens", 4096)
            )
            
            if response.error:
                self.task.status = "failed"
                self.task.error = response.error
                return f"Error: {response.error}"
            
            self.task.status = "completed"
            self.task.result = response.content or ""
            self.task.completed_at = datetime.now()
            
            if callback:
                await callback(self.task)
            
            return self.task.result
            
        except Exception as e:
            self.task.status = "failed"
            self.task.error = str(e)
            self.task.completed_at = datetime.now()
            return f"Error: {e}"
    
    def cancel(self):
        """Cancel the subagent."""
        self._cancelled = True


class SubagentManager:
    """Manages multiple subagents for parallel execution."""
    
    def __init__(self, provider_manager):
        self.provider_manager = provider_manager
        self.active_tasks: Dict[str, Subagent] = {}
        self.completed_tasks: Dict[str, SubagentTask] = {}
    
    async def spawn(
        self,
        name: str,
        description: str,
        prompt: str,
        model_config: Dict[str, Any],
        callback: Optional[Callable] = None
    ) -> str:
        """
        Spawn a new subagent to handle a task.
        
        Args:
            name: Task name
            description: Brief description
            prompt: Full prompt for the subagent
            model_config: Model configuration
            callback: Optional callback when task completes
        
        Returns:
            Task ID
        """
        task = SubagentTask(
            id=f"sub_{uuid.uuid4().hex[:8]}",
            name=name,
            description=description,
            prompt=prompt
        )
        
        subagent = Subagent(task, model_config)
        self.active_tasks[task.id] = subagent
        
        # Run in background
        asyncio.create_task(self._run_subagent(subagent, callback))
        
        return task.id
    
    async def _run_subagent(self, subagent: Subagent, callback: Optional[Callable]):
        """Run subagent and cleanup."""
        try:
            await subagent.run(self.provider_manager, callback)
        finally:
            self.completed_tasks[subagent.task.id] = subagent.task
            self.active_tasks.pop(subagent.task.id, None)
    
    async def spawn_parallel(
        self,
        tasks: List[Dict[str, Any]],
        model_config: Dict[str, Any],
        max_concurrent: int = 3
    ) -> List[SubagentTask]:
        """
        Spawn multiple subagents in parallel with concurrency limit.
        
        Args:
            tasks: List of task dicts with name, description, prompt
            model_config: Model configuration
            max_concurrent: Maximum concurrent subagents
        
        Returns:
            List of completed tasks
        """
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def run_with_limit(task_def: Dict) -> SubagentTask:
            async with semaphore:
                task = SubagentTask(
                    id=f"sub_{uuid.uuid4().hex[:8]}",
                    name=task_def["name"],
                    description=task_def["description"],
                    prompt=task_def["prompt"]
                )
                
                subagent = Subagent(task, model_config)
                self.active_tasks[task.id] = subagent
                
                try:
                    await subagent.run(self.provider_manager)
                finally:
                    self.completed_tasks[task.id] = task
                    self.active_tasks.pop(task.id, None)
                
                return task
        
        # Run all tasks
        results = await asyncio.gather(
            *[run_with_limit(t) for t in tasks],
            return_exceptions=True
        )
        
        # Filter out exceptions
        tasks_completed = []
        for r in results:
            if isinstance(r, Exception):
                print(f"[Subagent] Task failed: {r}")
            else:
                tasks_completed.append(r)
        
        return tasks_completed
    
    def get_task(self, task_id: str) -> Optional[SubagentTask]:
        """Get task by ID."""
        if task_id in self.active_tasks:
            return self.active_tasks[task_id].task
        return self.completed_tasks.get(task_id)
    
    def list_active(self) -> List[SubagentTask]:
        """List all active tasks."""
        return [s.task for s in self.active_tasks.values()]
    
    async def cancel_all(self) -> int:
        """Cancel all active tasks."""
        count = 0
        for subagent in self.active_tasks.values():
            subagent.cancel()
            count += 1
        
        # Wait a bit for cancellation
        await asyncio.sleep(0.5)
        self.active_tasks.clear()
        return count
    
    async def wait_for_completion(self, task_ids: List[str], timeout: float = 300) -> bool:
        """Wait for specific tasks to complete."""
        start = datetime.now()
        
        while True:
            # Check if all done
            all_done = all(
                self.get_task(tid) and self.get_task(tid).status in ("completed", "failed")
                for tid in task_ids
            )
            
            if all_done:
                return True
            
            # Check timeout
            elapsed = (datetime.now() - start).total_seconds()
            if elapsed > timeout:
                return False
            
            await asyncio.sleep(0.5)


# Tool definitions for LLM
SPAWN_TOOL = {
    "name": "spawn_subagent",
    "description": "Spawn a subagent to handle a specific task in parallel. Use this to break down complex tasks into smaller pieces that can be worked on simultaneously.",
    "input_schema": {
        "type": "object",
        "properties": {
            "name": {
                "type": "string",
                "description": "Short name for the task"
            },
            "description": {
                "type": "string",
                "description": "Brief description of what the subagent should do"
            },
            "prompt": {
                "type": "string",
                "description": "Full prompt/instructions for the subagent"
            }
        },
        "required": ["name", "description", "prompt"]
    }
}


SPAWN_PARALLEL_TOOL = {
    "name": "spawn_parallel",
    "description": "Spawn multiple subagents in parallel to work on different parts of a task simultaneously.",
    "input_schema": {
        "type": "object",
        "properties": {
            "tasks": {
                "type": "array",
                "description": "List of tasks to spawn",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "description": {"type": "string"},
                        "prompt": {"type": "string"}
                    }
                }
            },
            "max_concurrent": {
                "type": "integer",
                "description": "Maximum number of concurrent subagents (default: 3)",
                "default": 3
            }
        },
        "required": ["tasks"]
    }
}


WAIT_FOR_SUBAGENTS_TOOL = {
    "name": "wait_for_subagents",
    "description": "Wait for subagents to complete and get their results.",
    "input_schema": {
        "type": "object",
        "properties": {
            "task_ids": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of task IDs to wait for"
            },
            "timeout": {
                "type": "integer",
                "description": "Maximum seconds to wait (default: 300)",
                "default": 300
            }
        },
        "required": ["task_ids"]
    }
}


GET_SUBAGENT_RESULT_TOOL = {
    "name": "get_subagent_result",
    "description": "Get the result of a completed subagent task.",
    "input_schema": {
        "type": "object",
        "properties": {
            "task_id": {
                "type": "string",
                "description": "Task ID"
            }
        },
        "required": ["task_id"]
    }
}
