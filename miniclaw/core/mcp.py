"""
MCP (Model Context Protocol) client for MiniClaw.

MCP allows connecting to external tool servers like:
- Filesystem servers
- Database servers  
- Git servers
- Custom tool servers

Similar to NanoBot's MCP implementation.
"""

import asyncio
import json
import subprocess
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass
from contextlib import asynccontextmanager


@dataclass
class MCPTool:
    """An MCP tool definition."""
    name: str
    description: str
    input_schema: Dict[str, Any]
    server_name: str


class MCPServer:
    """Connection to an MCP server via stdio."""
    
    def __init__(self, name: str, command: str, args: List[str] = None, env: Dict[str, str] = None):
        self.name = name
        self.command = command
        self.args = args or []
        self.env = env or {}
        self.process: Optional[subprocess.Popen] = None
        self.tools: List[MCPTool] = []
        self._lock = asyncio.Lock()
    
    async def start(self) -> bool:
        """Start the MCP server process."""
        try:
            # Merge with current environment
            env = {**dict(subprocess.os.environ), **self.env}
            
            self.process = subprocess.Popen(
                [self.command] + self.args,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
                text=True,
                bufsize=1
            )
            
            # Initialize connection
            init_result = await self._send_request({
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "miniclaw", "version": "1.0.0"}
                }
            })
            
            if init_result:
                # List tools
                await self._list_tools()
                return True
            
            return False
            
        except Exception as e:
            print(f"[MCP] Failed to start server {self.name}: {e}")
            return False
    
    async def _send_request(self, request: Dict) -> Optional[Dict]:
        """Send JSON-RPC request to server."""
        if not self.process or self.process.poll() is not None:
            return None
        
        try:
            # Send request
            request_line = json.dumps(request) + "\n"
            self.process.stdin.write(request_line)
            self.process.stdin.flush()
            
            # Read response (simple line-based for now)
            response_line = self.process.stdout.readline()
            if not response_line:
                return None
            
            return json.loads(response_line)
            
        except Exception as e:
            print(f"[MCP] Request error: {e}")
            return None
    
    async def _list_tools(self) -> None:
        """List available tools from server."""
        result = await self._send_request({
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list"
        })
        
        if result and "result" in result:
            tools_data = result["result"].get("tools", [])
            self.tools = [
                MCPTool(
                    name=t["name"],
                    description=t.get("description", ""),
                    input_schema=t.get("inputSchema", {}),
                    server_name=self.name
                )
                for t in tools_data
            ]
            print(f"[MCP] Server {self.name} has {len(self.tools)} tools")
    
    async def call_tool(self, tool_name: str, arguments: Dict) -> str:
        """Call a tool on this server."""
        result = await self._send_request({
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": arguments
            }
        })
        
        if result:
            if "result" in result:
                content = result["result"].get("content", [])
                # Extract text content
                texts = []
                for item in content:
                    if item.get("type") == "text":
                        texts.append(item.get("text", ""))
                return "\n".join(texts) or "Tool executed successfully"
            elif "error" in result:
                return f"Tool error: {result['error']}"
        
        return "Tool call failed"
    
    async def stop(self) -> None:
        """Stop the MCP server."""
        if self.process:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except:
                self.process.kill()
            self.process = None


class MCPManager:
    """Manages multiple MCP servers."""
    
    def __init__(self):
        self.servers: Dict[str, MCPServer] = {}
        self._all_tools: List[MCPTool] = []
    
    def add_server(self, name: str, command: str, args: List[str] = None, 
                   env: Dict[str, str] = None) -> MCPServer:
        """Add an MCP server configuration."""
        server = MCPServer(name, command, args, env)
        self.servers[name] = server
        return server
    
    async def start_all(self) -> None:
        """Start all configured servers."""
        for name, server in self.servers.items():
            print(f"[MCP] Starting server: {name}")
            if await server.start():
                self._all_tools.extend(server.tools)
        
        print(f"[MCP] Total tools available: {len(self._all_tools)}")
    
    async def stop_all(self) -> None:
        """Stop all servers."""
        for server in self.servers.values():
            await server.stop()
    
    def get_all_tools(self) -> List[Dict]:
        """Get all tools from all servers for LLM."""
        return [
            {
                "name": f"mcp_{tool.server_name}_{tool.name}",
                "description": f"[{tool.server_name}] {tool.description}",
                "input_schema": tool.input_schema
            }
            for tool in self._all_tools
        ]
    
    async def execute_tool(self, full_name: str, arguments: Dict) -> str:
        """Execute a tool by its full name (mcp_servername_toolname)."""
        # Parse name
        if not full_name.startswith("mcp_"):
            return f"Invalid MCP tool name: {full_name}"
        
        parts = full_name.split("_", 2)
        if len(parts) != 3:
            return f"Invalid MCP tool name format: {full_name}"
        
        _, server_name, tool_name = parts
        
        server = self.servers.get(server_name)
        if not server:
            return f"MCP server not found: {server_name}"
        
        return await server.call_tool(tool_name, arguments)


# Common MCP server configurations
MCP_SERVER_TEMPLATES = {
    "filesystem": {
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-filesystem", "/workspace"],
    },
    "sqlite": {
        "command": "uvx",
        "args": ["-y", "mcp-server-sqlite", "--db-path", "/workspace/data.db"],
    },
    "git": {
        "command": "uvx",
        "args": ["-y", "mcp-server-git"],
    },
    "github": {
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-github"],
        "env": {"GITHUB_PERSONAL_ACCESS_TOKEN": ""}
    },
    "puppeteer": {
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-puppeteer"],
    }
}
