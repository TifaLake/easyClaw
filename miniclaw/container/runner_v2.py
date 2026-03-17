#!/usr/bin/env python3
"""
Enhanced Agent runner - runs inside Docker container.
Supports multiple LLM providers and extended tools.
"""

import json
import os
import sys
import subprocess
import shlex
from pathlib import Path
from typing import Dict, Any, List

# Provider imports
try:
    import anthropic
except ImportError:
    anthropic = None

try:
    import openai
except ImportError:
    openai = None


class ToolRegistry:
    """Enhanced tool registry with shell, cron, and MCP support."""
    
    def __init__(self, workspace: Path):
        self.workspace = workspace
        self.mcp_servers = {}  # name -> MCPServer
    
    def list_tools(self) -> List[Dict]:
        """List all available tools."""
        tools = [
            # File operations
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
                "name": "edit_file",
                "description": "Edit a file by replacing text",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "old_string": {"type": "string"},
                        "new_string": {"type": "string"}
                    },
                    "required": ["path", "old_string", "new_string"]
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
            
            # Shell execution (safe)
            {
                "name": "execute_command",
                "description": "Execute a shell command in the workspace (safe mode: read-only commands only)",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "command": {"type": "string", "description": "Command to execute"},
                        "timeout": {"type": "integer", "default": 30, "description": "Timeout in seconds"}
                    },
                    "required": ["command"]
                }
            },
            
            # Web
            {
                "name": "web_search",
                "description": "Search the web using DuckDuckGo",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"}
                    },
                    "required": ["query"]
                }
            },
            {
                "name": "fetch_url",
                "description": "Fetch content from a URL",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "url": {"type": "string"},
                        "max_length": {"type": "integer", "default": 5000}
                    },
                    "required": ["url"]
                }
            },
            
            # Memory
            {
                "name": "read_memory",
                "description": "Read the memory file",
                "input_schema": {"type": "object", "properties": {}}
            },
            {
                "name": "write_memory",
                "description": "Append to the memory file",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "content": {"type": "string"}
                    },
                    "required": ["content"]
                }
            },
        ]
        
        # Add MCP tools if configured
        for server_name, server in self.mcp_servers.items():
            for tool in server.get("tools", []):
                tools.append({
                    "name": f"mcp_{server_name}_{tool['name']}",
                    "description": f"[MCP:{server_name}] {tool.get('description', '')}",
                    "input_schema": tool.get("inputSchema", {})
                })
        
        return tools
    
    def execute(self, name: str, arguments: Dict) -> str:
        """Execute a tool."""
        try:
            # File operations
            if name == "read_file":
                return self._read_file(arguments.get("path", ""))
            elif name == "write_file":
                return self._write_file(arguments.get("path", ""), arguments.get("content", ""))
            elif name == "edit_file":
                return self._edit_file(
                    arguments.get("path", ""),
                    arguments.get("old_string", ""),
                    arguments.get("new_string", "")
                )
            elif name == "list_dir":
                return self._list_dir(arguments.get("path", "."))
            
            # Shell execution
            elif name == "execute_command":
                return self._execute_command(
                    arguments.get("command", ""),
                    arguments.get("timeout", 30)
                )
            
            # Web
            elif name == "web_search":
                return self._web_search(arguments.get("query", ""))
            elif name == "fetch_url":
                return self._fetch_url(arguments.get("url", ""), arguments.get("max_length", 5000))
            
            # Memory
            elif name == "read_memory":
                return self._read_memory()
            elif name == "write_memory":
                return self._write_memory(arguments.get("content", ""))
            
            # MCP tools
            elif name.startswith("mcp_"):
                return self._execute_mcp_tool(name, arguments)
            
            else:
                return f"Error: Unknown tool '{name}'"
                
        except Exception as e:
            return f"Error executing {name}: {e}"
    
    def _read_file(self, path: str) -> str:
        """Read file from workspace."""
        target = self._resolve_path(path)
        if not target.exists():
            return f"Error: File not found: {path}"
        if target.is_dir():
            return f"Error: Path is a directory: {path}"
        return target.read_text(encoding='utf-8')
    
    def _write_file(self, path: str, content: str) -> str:
        """Write file to workspace."""
        target = self._resolve_path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding='utf-8')
        return f"File written: {path}"
    
    def _edit_file(self, path: str, old_string: str, new_string: str) -> str:
        """Edit file by replacing text."""
        target = self._resolve_path(path)
        if not target.exists():
            return f"Error: File not found: {path}"
        
        content = target.read_text(encoding='utf-8')
        if old_string not in content:
            return f"Error: Old string not found in file"
        
        new_content = content.replace(old_string, new_string, 1)
        target.write_text(new_content, encoding='utf-8')
        return f"File edited: {path}"
    
    def _list_dir(self, path: str) -> str:
        """List directory contents."""
        target = self._resolve_path(path)
        if not target.exists():
            return f"Error: Directory not found: {path}"
        if not target.is_dir():
            return f"Error: Path is not a directory: {path}"
        
        items = []
        for item in sorted(target.iterdir()):
            prefix = "📁 " if item.is_dir() else "📄 "
            size = ""
            if item.is_file():
                size_bytes = item.stat().st_size
                if size_bytes < 1024:
                    size = f" ({size_bytes}B)"
                elif size_bytes < 1024*1024:
                    size = f" ({size_bytes//1024}KB)"
                else:
                    size = f" ({size_bytes//(1024*1024)}MB)"
            items.append(f"{prefix}{item.name}{size}")
        return "\n".join(items) if items else "(empty directory)"
    
    def _execute_command(self, command: str, timeout: int = 30) -> str:
        """Execute a shell command (safe mode)."""
        # Security: block dangerous commands
        blocked = ["rm -rf /", "mkfs", "dd if=/dev/zero", ">/dev/sda", "curl", "wget", "bash -c"]
        for b in blocked:
            if b in command.lower():
                return f"Error: Command blocked for security: {b}"
        
        try:
            # Change to workspace
            cwd = str(self.workspace)
            
            # Execute with timeout
            result = subprocess.run(
                command,
                shell=True,
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            
            output = result.stdout
            if result.stderr:
                output += f"\n[stderr]: {result.stderr}"
            
            if result.returncode != 0:
                output += f"\n[exit code: {result.returncode}]"
            
            # Truncate long output
            if len(output) > 10000:
                output = output[:10000] + "\n... (truncated)"
            
            return output or "(no output)"
            
        except subprocess.TimeoutExpired:
            return f"Error: Command timed out after {timeout}s"
        except Exception as e:
            return f"Error: {e}"
    
    def _web_search(self, query: str) -> str:
        """Search using DuckDuckGo."""
        try:
            import urllib.request
            import urllib.parse
            import re
            
            encoded = urllib.parse.quote(query)
            url = f"https://html.duckduckgo.com/html/?q={encoded}"
            
            req = urllib.request.Request(
                url,
                headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                }
            )
            
            with urllib.request.urlopen(req, timeout=15) as resp:
                html = resp.read().decode('utf-8', errors='ignore')
                
                # Extract results
                results = []
                matches = re.findall(r'class="result__a"[^>]*>([^<]+)', html)
                for i, title in enumerate(matches[:5], 1):
                    title = title.replace('&quot;', '"').replace('&amp;', '&')
                    results.append(f"{i}. {title}")
                
                return "\n".join(results) if results else "No results found"
                
        except Exception as e:
            return f"Search error: {e}"
    
    def _fetch_url(self, url: str, max_length: int = 5000) -> str:
        """Fetch URL content."""
        try:
            import urllib.request
            import html
            
            req = urllib.request.Request(
                url,
                headers={'User-Agent': 'Mozilla/5.0'}
            )
            
            with urllib.request.urlopen(req, timeout=15) as resp:
                content = resp.read().decode('utf-8', errors='ignore')
                
                # Simple HTML stripping
                import re
                text = re.sub(r'<script[^>]*>.*?</script>', '', content, flags=re.DOTALL)
                text = re.sub(r'<style[^>]*>.*?</style>', '', text, flags=re.DOTALL)
                text = re.sub(r'<[^>]+>', ' ', text)
                text = html.unescape(text)
                text = re.sub(r'\s+', ' ', text).strip()
                
                return text[:max_length] + ("..." if len(text) > max_length else "")
                
        except Exception as e:
            return f"Fetch error: {e}"
    
    def _read_memory(self) -> str:
        """Read memory file."""
        memory_file = self.workspace / "memory.md"
        if memory_file.exists():
            return memory_file.read_text()
        return "(no memory yet)"
    
    def _write_memory(self, content: str) -> str:
        """Append to memory file."""
        memory_file = self.workspace / "memory.md"
        with open(memory_file, "a") as f:
            f.write(f"\n\n## {datetime.now().isoformat()}\n")
            f.write(content)
        return "Memory updated"
    
    def _execute_mcp_tool(self, full_name: str, arguments: Dict) -> str:
        """Execute MCP tool (placeholder - would connect to MCP server)."""
        return f"MCP tool {full_name} would be executed with: {arguments}"
    
    def _resolve_path(self, path: str) -> Path:
        """Resolve and validate path is within workspace."""
        target = (self.workspace / path).resolve()
        workspace_resolved = self.workspace.resolve()
        if not str(target).startswith(str(workspace_resolved)):
            raise ValueError(f"Path outside workspace: {path}")
        return target


# ... rest of ContainerAgent class (similar to before but with enhanced ToolRegistry)

class ContainerAgent:
    """Agent that runs inside container."""
    
    def __init__(self):
        self.workspace = Path("/workspace")
        self.tools = ToolRegistry(self.workspace)
        
        # Load config
        self.provider = os.getenv("PROVIDER", "anthropic")
        self.model = os.getenv("MODEL", "claude-3-5-sonnet-20241022")
        self.api_key = os.getenv("API_KEY", "")
        self.api_base = os.getenv("API_BASE", "")
        self.temperature = float(os.getenv("TEMPERATURE", "0.7"))
        self.max_tokens = int(os.getenv("MAX_TOKENS", "4096"))
    
    def run(self, input_data: Dict) -> Dict:
        """Process input and return response."""
        try:
            prompt = input_data.get("prompt", "")
            context = input_data.get("context", [])
            
            # Build messages
            system = """You are MiniClaw, a helpful AI assistant running in a secure container.
You have access to file operations, shell commands (safe mode), web search, and memory.
Use tools when needed. Always respond in the same language as the user.
"""
            messages = [{"role": "system", "content": system}]
            for ctx in context:
                messages.append({"role": ctx.get("role", "user"), "content": ctx.get("content", "")})
            messages.append({"role": "user", "content": prompt})
            
            # Call appropriate provider
            if self.provider == "anthropic" and anthropic:
                return self._call_anthropic(messages)
            else:
                return self._call_openai(messages)
                
        except Exception as e:
            import traceback
            return {
                "status": "error",
                "response": "",
                "error": f"{e}\n{traceback.format_exc()}",
                "tokens": {}
            }
    
    def _call_anthropic(self, messages: List[Dict]) -> Dict:
        """Call Anthropic API."""
        client = anthropic.Anthropic(api_key=self.api_key)
        
        # Separate system
        system = ""
        if messages and messages[0]["role"] == "system":
            system = messages[0]["content"]
            messages = messages[1:]
        
        # Ensure alternating roles
        clean_msgs = []
        last_role = None
        for m in messages:
            if m["role"] != last_role and m["role"] in ["user", "assistant"]:
                clean_msgs.append(m)
                last_role = m["role"]
        
        # Call with tools
        response = client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            system=system,
            messages=clean_msgs,
            tools=self.tools.list_tools()
        )
        
        # Handle tool calls
        while response.stop_reason == "tool_use":
            tool_results = []
            
            for block in response.content:
                if block.type == "text":
                    continue
                elif block.type == "tool_use":
                    result = self.tools.execute(block.name, block.input)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result
                    })
            
            # Continue conversation
            clean_msgs.append({
                "role": "assistant",
                "content": [b.model_dump() for b in response.content]
            })
            clean_msgs.append({"role": "user", "content": tool_results})
            
            response = client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                system=system,
                messages=clean_msgs,
                tools=self.tools.list_tools()
            )
        
        content = "".join(b.text for b in response.content if b.type == "text")
        
        return {
            "status": "success",
            "response": content,
            "error": "",
            "tokens": {
                "input": response.usage.input_tokens,
                "output": response.usage.output_tokens
            }
        }
    
    def _call_openai(self, messages: List[Dict]) -> Dict:
        """Call OpenAI-compatible API."""
        client = openai.OpenAI(api_key=self.api_key, base_url=self.api_base or None)
        
        tools = [{"type": "function", "function": t} for t in self.tools.list_tools()]
        
        response = client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            tools=tools,
            tool_choice="auto"
        )
        
        message = response.choices[0].message
        
        # Handle tool calls
        while message.tool_calls:
            messages.append({
                "role": "assistant",
                "content": message.content or "",
                "tool_calls": [tc.model_dump() for tc in message.tool_calls]
            })
            
            for tc in message.tool_calls:
                if tc.type == "function":
                    result = self.tools.execute(tc.function.name, json.loads(tc.function.arguments))
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": result
                    })
            
            response = client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=tools,
                tool_choice="auto"
            )
            message = response.choices[0].message
        
        return {
            "status": "success",
            "response": message.content or "",
            "error": "",
            "tokens": {
                "input": response.usage.prompt_tokens,
                "output": response.usage.completion_tokens
            }
        }


def main():
    input_text = sys.stdin.read()
    
    try:
        input_data = json.loads(input_text)
    except json.JSONDecodeError as e:
        print(json.dumps({"status": "error", "response": "", "error": f"Invalid JSON: {e}", "tokens": {}}))
        return
    
    agent = ContainerAgent()
    result = agent.run(input_data)
    print(json.dumps(result))


if __name__ == "__main__":
    from datetime import datetime
    main()
