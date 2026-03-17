"""
Docker container management for secure agent execution.
"""

import docker
import json
import asyncio
import uuid
from datetime import datetime
from typing import Optional, Dict, Any, Callable, List
from pathlib import Path


class ContainerManager:
    """Manages Docker containers for agent execution."""
    
    def __init__(self, workspace: Path, image: str = "miniclaw-agent:latest"):
        self.client = docker.from_env()
        self.workspace = Path(workspace)
        self.image = image
        self._running_containers: Dict[str, docker.models.containers.Container] = {}
    
    async def ensure_image(self) -> bool:
        """Ensure agent image exists, build if needed."""
        try:
            self.client.images.get(self.image)
            return True
        except docker.errors.ImageNotFound:
            try:
                # Build from container/Dockerfile
                dockerfile_path = Path(__file__).parent.parent / "container"
                if not dockerfile_path.exists():
                    raise RuntimeError(f"Container path not found: {dockerfile_path}")
                
                print(f"[Container] Building image {self.image}...")
                self.client.images.build(
                    path=str(dockerfile_path),
                    tag=self.image,
                    rm=True
                )
                print(f"[Container] Image built successfully")
                return True
            except Exception as e:
                print(f"[Container] Failed to build image: {e}")
                return False
    
    async def run_agent(
        self,
        session_id: str,
        prompt: str,
        context_messages: list,
        model_config: Dict[str, Any],
        on_output: Optional[Callable[[str], None]] = None,
        timeout: int = 300,
        media_files: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Run agent in isolated container.
        
        Args:
            session_id: Unique session identifier (channel:chat_id)
            prompt: User prompt to process
            context_messages: Previous messages for context
            model_config: Model configuration (provider, model, api_key, etc.)
            on_output: Callback for streaming output (not implemented yet)
            timeout: Maximum execution time in seconds
            media_files: Optional list of media files [{"type": "image|audio", "path": str}]
        
        Returns:
            {"status": "success"|"error", "response": str, "error": str, "tokens": {...}}
        """
        # Prepare session workspace
        session_workspace = self.workspace / "sessions" / session_id.replace(":", "_")
        session_workspace.mkdir(parents=True, exist_ok=True)
        
        # Prepare memory file
        memory_file = self.workspace / "memory.md"
        if not memory_file.exists():
            memory_file.write_text("# MiniClaw Memory\n\n")
        
        # Copy media files to session workspace
        media_mounts = []
        if media_files:
            for media in media_files:
                src_path = media.get("path")
                if src_path and Path(src_path).exists():
                    # Copy to session workspace for container access
                    dest_name = Path(src_path).name
                    dest_path = session_workspace / dest_name
                    import shutil
                    shutil.copy2(src_path, dest_path)
                    media_mounts.append({
                        "type": media.get("type", "file"),
                        "path": f"/workspace/{dest_name}"
                    })
        
        # Prepare container input
        container_input = {
            "session_id": session_id,
            "prompt": prompt,
            "context": context_messages,
            "model_config": model_config,
            "media_files": media_mounts
        }
        
        # Prepare mounts
        mounts = {
            str(session_workspace): {"bind": "/workspace", "mode": "rw"},
            str(memory_file): {"bind": "/workspace/memory.md", "mode": "ro"},
        }
        
        # Environment variables for API keys
        env = {
            "PROVIDER": model_config.get("provider", "anthropic"),
            "MODEL": model_config.get("model", "claude-3-5-sonnet-20241022"),
            "API_KEY": model_config.get("api_key", ""),
            "API_BASE": model_config.get("api_base", ""),
            "TEMPERATURE": str(model_config.get("temperature", 0.7)),
            "MAX_TOKENS": str(model_config.get("max_tokens", 4096)),
        }
        
        # Add optional headers
        if "extra_headers" in model_config:
            env["EXTRA_HEADERS"] = json.dumps(model_config["extra_headers"])
        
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
            
            self._running_containers[container_name] = container
            
            # Send input via stdin
            socket = container.attach_socket(params={'stdin': 1, 'stream': 1})
            socket._sock.send(json.dumps(container_input).encode('utf-8'))
            socket._sock.close()
            
            # Wait for completion with timeout
            start_time = datetime.now()
            
            while True:
                container.reload()
                
                if container.status == "exited":
                    break
                
                # Check timeout
                elapsed = (datetime.now() - start_time).total_seconds()
                if elapsed > timeout:
                    container.kill()
                    return {
                        "status": "error",
                        "response": "",
                        "error": f"Container timeout after {timeout}s",
                        "tokens": {}
                    }
                
                await asyncio.sleep(0.5)
            
            # Get logs
            logs = container.logs(stdout=True, stderr=True).decode('utf-8')
            
            # Cleanup
            container.remove(force=True)
            self._running_containers.pop(container_name, None)
            
            # Parse output (last line should be JSON)
            lines = logs.strip().split('\n')
            
            # Find the JSON output line (usually the last non-empty line)
            output = None
            for line in reversed(lines):
                line = line.strip()
                if line:
                    try:
                        output = json.loads(line)
                        break
                    except json.JSONDecodeError:
                        continue
            
            if output is None:
                return {
                    "status": "error",
                    "response": "",
                    "error": f"Failed to parse container output. Logs:\n{logs[-1000:]}",
                    "tokens": {}
                }
            
            return output
                
        except docker.errors.ContainerError as e:
            return {
                "status": "error", 
                "response": "",
                "error": f"Container error: {e}",
                "tokens": {}
            }
        except Exception as e:
            # Cleanup on error
            try:
                container = self._running_containers.pop(container_name, None)
                if container:
                    container.remove(force=True)
            except:
                pass
            
            return {
                "status": "error",
                "response": "", 
                "error": f"Execution error: {e}",
                "tokens": {}
            }
    
    def cleanup_orphans(self) -> int:
        """Remove orphaned containers from previous runs."""
        removed = 0
        
        for container in self.client.containers.list(all=True):
            if container.name.startswith("miniclaw-"):
                try:
                    container.remove(force=True)
                    removed += 1
                except Exception as e:
                    print(f"[Container] Failed to remove orphan {container.name}: {e}")
        
        return removed
    
    def stop_container(self, container_name: str) -> bool:
        """Stop a running container."""
        try:
            container = self._running_containers.get(container_name)
            if container:
                container.kill()
                container.remove(force=True)
                self._running_containers.pop(container_name, None)
                return True
            
            # Try to find by name
            container = self.client.containers.get(container_name)
            container.remove(force=True)
            return True
            
        except docker.errors.NotFound:
            return False
        except Exception as e:
            print(f"[Container] Failed to stop container: {e}")
            return False
    
    def list_running(self) -> list:
        """List currently running MiniClaw containers."""
        return [
            {
                "name": c.name,
                "id": c.id[:12],
                "status": c.status,
                "started": c.attrs["State"]["StartedAt"],
            }
            for c in self.client.containers.list()
            if c.name.startswith("miniclaw-")
        ]
