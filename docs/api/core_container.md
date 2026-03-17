# Core Container Module API Documentation

## Module: `core/container.py`

Docker 容器管理，提供安全的 Agent 执行环境。

---

## Class: `ContainerManager`

Docker 容器管理器。

### Constructor

#### `__init__(workspace: Path, image: str = "miniclaw-agent:latest")`

初始化容器管理器。

**Parameters:**
- `workspace` (Path): 工作目录路径
- `image` (str): Docker 镜像名称，默认 "miniclaw-agent:latest"

**Example:**
```python
from pathlib import Path
from core.container import ContainerManager

manager = ContainerManager(
    workspace=Path("./data"),
    image="miniclaw-agent:latest"
)
```

---

### Public Methods

#### `ensure_image() -> bool`

检查容器镜像是否存在。

**Returns:**
- `bool`: 镜像是否存在

**Behavior:**
- 检查本地 Docker 镜像
- 如果存在返回 True，否则返回 False

#### `cleanup_orphans() -> int`

清理孤儿容器。

**Returns:**
- `int`: 清理的容器数量

**Behavior:**
- 查找已停止的 miniclaw 容器
- 删除这些容器
- 返回删除数量

#### `async run_agent(session_id: str, prompt: str, context_messages: list, model_config: Dict[str, Any], media_files: Optional[List[Dict]] = None, timeout: int = 300) -> Dict[str, Any]`

在容器中运行 Agent。

**Parameters:**
- `session_id` (str): 会话ID
- `prompt` (str): 用户提示词
- `context_messages` (list): 上下文消息列表
- `model_config` (Dict[str, Any]): 模型配置
  ```python
  {
      "provider": "anthropic",
      "model": "claude-3-5-sonnet-20241022",
      "api_key": "sk-...",
      "temperature": 0.7,
      "max_tokens": 4096
  }
  ```
- `media_files` (Optional[List[Dict]]): 媒体文件列表
  ```python
  [
      {"type": "image", "path": "/workspace/img.jpg"},
      {"type": "audio", "path": "/workspace/audio.mp3"}
  ]
  ```
- `timeout` (int): 超时时间（秒），默认 300

**Returns:**
- `Dict[str, Any]`: 执行结果
  ```python
  {
      "status": "success",  # 或 "error"
      "response": "回答内容",
      "error": "",  # 错误信息
      "tokens": {
          "input": 100,
          "output": 50
      }
  }
  ```

**Processing Flow:**
1. 准备会话工作区
2. 复制媒体文件到工作区
3. 构建容器输入数据
4. 启动 Docker 容器
5. 等待执行完成或超时
6. 解析容器输出
7. 清理容器
8. 返回结果

**Example:**
```python
result = await manager.run_agent(
    session_id="wechat:user123",
    prompt="你好",
    context_messages=[{"role": "user", "content": "[User] Hello"}],
    model_config={
        "provider": "anthropic",
        "model": "claude-3-5-sonnet-20241022",
        "api_key": "sk-..."
    },
    media_files=[{"type": "image", "path": "/tmp/img.jpg"}],
    timeout=300
)

if result["status"] == "success":
    print(result["response"])
else:
    print(f"Error: {result['error']}")
```

---

### Private Methods

#### `_prepare_session_workspace(session_id: str) -> Path`

准备会话工作区。

**Parameters:**
- `session_id` (str): 会话ID

**Returns:**
- `Path`: 工作区路径

**Behavior:**
- 创建 `workspace/sessions/{session_id}/` 目录
- 返回路径

#### `_build_container_input(session_id: str, prompt: str, context: list, model_config: Dict, media_files: List[Dict]) -> Dict`

构建容器输入数据。

**Parameters:**
- `session_id` (str): 会话ID
- `prompt` (str): 提示词
- `context` (list): 上下文
- `model_config` (Dict): 模型配置
- `media_files` (List[Dict]): 媒体文件

**Returns:**
- `Dict`: 输入数据字典

#### `_parse_container_output(logs: str) -> Dict[str, Any]`

解析容器输出日志。

**Parameters:**
- `logs` (str): 容器日志

**Returns:**
- `Dict[str, Any]`: 解析后的结果

---

## Container Input Format

容器接收的输入数据格式：

```json
{
    "session_id": "wechat:user123",
    "prompt": "用户问题",
    "context": [
        {"role": "user", "content": "[张三] 你好"},
        {"role": "assistant", "content": "[MiniClaw] 你好！"}
    ],
    "model_config": {
        "provider": "anthropic",
        "model": "claude-3-5-sonnet-20241022",
        "api_key": "sk-...",
        "temperature": 0.7,
        "max_tokens": 4096
    },
    "media_files": [
        {"type": "image", "path": "/workspace/img_123.jpg"}
    ]
}
```

---

## Container Output Format

容器输出的结果格式：

```json
{
    "status": "success",
    "response": "回答内容",
    "error": "",
    "tokens": {
        "input": 100,
        "output": 50
    }
}
```

错误时：

```json
{
    "status": "error",
    "response": "",
    "error": "错误描述",
    "tokens": {}
}
```

---

## Docker Configuration

### 容器资源限制

- **内存**: 512 MB
- **网络**: bridge 模式
- **用户**: agent (UID 1000)

### 挂载卷

| 宿主机路径 | 容器路径 | 权限 |
|-----------|---------|-----|
| `workspace/sessions/{session_id}/` | `/workspace` | rw |
| `workspace/memory.md` | `/workspace/memory.md` | ro |

### 环境变量

| 变量名 | 说明 |
|-------|-----|
| `PROVIDER` | LLM 提供商 |
| `MODEL` | 模型名称 |
| `API_KEY` | API 密钥 |
| `API_BASE` | 自定义 API URL |
| `TEMPERATURE` | 温度参数 |
| `MAX_TOKENS` | 最大 token 数 |
| `EXTRA_HEADERS` | 额外请求头（JSON） |

---

## Usage Example

```python
import asyncio
from pathlib import Path
from core.container import ContainerManager

async def main():
    manager = ContainerManager(
        workspace=Path("./data"),
        image="miniclaw-agent:latest"
    )
    
    # 检查镜像
    if not manager.ensure_image():
        print("请构建镜像: docker build -t miniclaw-agent:latest .")
        return
    
    # 清理孤儿容器
    cleaned = manager.cleanup_orphans()
    print(f"清理了 {cleaned} 个孤儿容器")
    
    # 运行 Agent
    result = await manager.run_agent(
        session_id="wechat:user123",
        prompt="你好，请介绍一下自己",
        context_messages=[],
        model_config={
            "provider": "anthropic",
            "model": "claude-3-5-sonnet-20241022",
            "api_key": "sk-..."
        }
    )
    
    print(result["response"])

asyncio.run(main())
```
