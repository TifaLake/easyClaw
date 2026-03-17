# Core MCP Module API Documentation

## Module: `core/mcp.py`

Model Context Protocol (MCP) 支持，连接外部工具服务器。

---

## Data Classes

### `MCPTool`

MCP 工具数据类。

```python
@dataclass
class MCPTool:
    name: str                # 工具名称
    description: str         # 工具描述
    input_schema: Dict       # 输入参数 Schema
```

**Methods:**

#### `to_dict() -> Dict`

转换为字典。

---

## Class: `MCPServer`

MCP 服务器连接。

### Constructor

#### `__init__(name: str, transport: str, **kwargs)`

初始化服务器连接。

**Parameters:**
- `name` (str): 服务器名称
- `transport` (str): 传输类型 ("stdio"/"sse")
- `**kwargs`: 额外参数

**For stdio transport:**
```python
MCPServer(
    name="filesystem",
    transport="stdio",
    command="npx",
    args=["-y", "@modelcontextprotocol/server-filesystem", "/workspace"]
)
```

**For sse transport:**
```python
MCPServer(
    name="remote",
    transport="sse",
    url="http://localhost:3000/sse"
)
```

---

### Methods

#### `async connect() -> bool`

连接服务器。

**Returns:**
- `bool`: 是否成功

#### `async disconnect() -> None`

断开连接。

#### `async get_tools() -> List[MCPTool]`

获取可用工具列表。

**Returns:**
- `List[MCPTool]`: 工具列表

#### `async execute_tool(name: str, params: Dict) -> Any`

执行工具。

**Parameters:**
- `name` (str): 工具名称
- `params` (Dict): 工具参数

**Returns:**
- `Any`: 执行结果

---

## Class: `MCPManager`

MCP 服务器管理器。

### Constructor

#### `__init__()`

初始化管理器。

---

### Methods

#### `add_server(name: str, transport: str, **config) -> MCPServer`

添加服务器。

**Parameters:**
- `name` (str): 服务器名称
- `transport` (str): 传输类型
- `**config`: 配置参数

**Returns:**
- `MCPServer`: 服务器实例

**Example:**
```python
manager = MCPManager()

# 添加文件系统服务器
manager.add_server(
    name="filesystem",
    transport="stdio",
    command="npx",
    args=["-y", "@modelcontextprotocol/server-filesystem", "/workspace"]
)

# 添加 SQLite 服务器
manager.add_server(
    name="sqlite",
    transport="stdio",
    command="uvx",
    args=["-y", "mcp-server-sqlite", "--db-path", "/workspace/data.db"]
)
```

#### `remove_server(name: str) -> None`

移除服务器。

**Parameters:**
- `name` (str): 服务器名称

#### `list_servers() -> List[str]`

列出所有服务器名称。

**Returns:**
- `List[str]`: 服务器名称列表

#### `async get_all_tools() -> List[MCPTool]`

获取所有服务器的工具。

**Returns:**
- `List[MCPTool]`: 合并的工具列表

#### `async execute_tool(server_name: str, tool_name: str, params: Dict) -> Any`

在指定服务器上执行工具。

**Parameters:**
- `server_name` (str): 服务器名称
- `tool_name` (str): 工具名称
- `params` (Dict): 工具参数

**Returns:**
- `Any`: 执行结果

---

## Tool Format Conversion

### MCP to Anthropic

```python
# MCP format
mcp_tool = {
    "name": "read_file",
    "description": "Read file content",
    "inputSchema": {
        "type": "object",
        "properties": {
            "path": {"type": "string"}
        },
        "required": ["path"]
    }
}

# Convert to Anthropic
anthropic_tool = {
    "name": mcp_tool["name"],
    "description": mcp_tool["description"],
    "input_schema": mcp_tool["inputSchema"]
}
```

### MCP to OpenAI

```python
# Convert to OpenAI
openai_tool = {
    "type": "function",
    "function": {
        "name": mcp_tool["name"],
        "description": mcp_tool["description"],
        "parameters": mcp_tool["inputSchema"]
    }
}
```

---

## Configuration

### Config File Example

```python
CONFIG = {
    "mcp_servers": {
        "filesystem": {
            "command": "npx",
            "args": ["-y", "@modelcontextprotocol/server-filesystem", "/workspace"]
        },
        "sqlite": {
            "command": "uvx",
            "args": ["-y", "mcp-server-sqlite", "--db-path", "/workspace/data.db"]
        },
        "github": {
            "command": "npx",
            "args": ["-y", "@modelcontextprotocol/server-github"],
            "env": {
                "GITHUB_PERSONAL_ACCESS_TOKEN": "..."
            }
        }
    }
}
```

---

## Usage Example

```python
import asyncio
from core.mcp import MCPManager

async def main():
    manager = MCPManager()
    
    # 添加服务器
    manager.add_server(
        name="filesystem",
        transport="stdio",
        command="npx",
        args=["-y", "@modelcontextprotocol/server-filesystem", "/workspace"]
    )
    
    # 获取所有工具
    tools = await manager.get_all_tools()
    print(f"Available tools: {[t.name for t in tools]}")
    
    # 执行工具
    result = await manager.execute_tool(
        server_name="filesystem",
        tool_name="read_file",
        params={"path": "test.txt"}
    )
    print(result)

asyncio.run(main())
```

---

## Available MCP Servers

| 服务器 | 功能 | 安装 |
|-------|-----|-----|
| filesystem | 文件读写 | `npx -y @modelcontextprotocol/server-filesystem` |
| sqlite | SQLite 数据库 | `uvx -y mcp-server-sqlite` |
| github | GitHub API | `npx -y @modelcontextprotocol/server-github` |
| fetch | 网络请求 | `uvx -y mcp-server-fetch` |
| brave-search | 搜索 | `npx -y @modelcontextprotocol/server-brave-search` |
