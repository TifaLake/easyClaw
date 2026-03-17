# Container Runner Module API Documentation

## Module: `container/runner.py`

容器内 Agent 执行器，处理 LLM 调用。

---

## Class: `ToolRegistry`

工具注册表，管理可用工具。

### Constructor

#### `__init__(workspace: Path)`

初始化工具注册表。

**Parameters:**
- `workspace` (Path): 工作区路径

---

### Methods

#### `list_tools() -> List[Dict]`

列出所有可用工具。

**Returns:**
- `List[Dict]`: 工具列表
  ```python
  [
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
      }
  ]
  ```

#### `execute(name: str, params: Dict) -> str`

执行指定工具。

**Parameters:**
- `name` (str): 工具名称
- `params` (Dict): 工具参数

**Returns:**
- `str`: 执行结果或错误信息

**Available Tools:**

| 工具名 | 功能 | 参数 |
|-------|-----|-----|
| `read_file` | 读取文件 | `path` |
| `write_file` | 写入文件 | `path`, `content` |
| `list_dir` | 列出目录 | `path` |
| `search_web` | 网络搜索 | `query` |

---

### Private Methods

#### `_resolve_path(path: str) -> Path`

解析并验证路径。

**Parameters:**
- `path` (str): 相对路径

**Returns:**
- `Path`: 绝对路径

**Raises:**
- `ValueError`: 路径超出工作区

**Security:**
- 阻止路径遍历攻击 (../../../etc/passwd)
- 确保路径在工作区内

#### `_read_file(path: str) -> str`

读取文件内容。

**Parameters:**
- `path` (str): 文件路径

**Returns:**
- `str`: 文件内容或错误信息

#### `_write_file(path: str, content: str) -> str`

写入文件。

**Parameters:**
- `path` (str): 文件路径
- `content` (str): 文件内容

**Returns:**
- `str`: 成功/失败信息

#### `_list_dir(path: str) -> str`

列出目录内容。

**Parameters:**
- `path` (str): 目录路径

**Returns:**
- `str`: 目录内容列表

#### `_search_duckduckgo(query: str) -> str`

使用 DuckDuckGo 搜索。

**Parameters:**
- `query` (str): 搜索关键词

**Returns:**
- `str`: 搜索结果

---

## Class: `ContainerAgent`

容器内 Agent 执行器。

### Constructor

#### `__init__()`

初始化 Agent。

**Loads Config From Environment:**
- `PROVIDER`: 提供商名称
- `MODEL`: 模型名称
- `API_KEY`: API 密钥
- `API_BASE`: 自定义 API URL
- `TEMPERATURE`: 温度参数 (默认 0.7)
- `MAX_TOKENS`: 最大 token 数 (默认 4096)
- `EXTRA_HEADERS`: 额外请求头 (JSON)

---

### Methods

#### `run(input_data: Dict) -> Dict`

处理输入并返回响应。

**Parameters:**
- `input_data` (Dict): 输入数据
  ```python
  {
      "session_id": "...",
      "prompt": "用户问题",
      "context": [...],
      "model_config": {...},
      "media_files": [...]
  }
  ```

**Returns:**
- `Dict`: 结果字典
  ```python
  {
      "status": "success",
      "response": "回答",
      "error": "",
      "tokens": {"input": 100, "output": 50}
  }
  ```

**Processing Flow:**
1. 处理媒体文件
2. 加载记忆
3. 构建系统提示词
4. 构建消息列表
5. 调用 LLM API
6. 处理工具调用
7. 返回结果

---

### Private Methods

#### `_process_media_files() -> str`

处理媒体文件。

**Returns:**
- `str`: 媒体信息文本

**Processing:**
- 图片: Base64 编码，添加到消息
- 音频: Whisper 转录

#### `_transcribe_audio(audio_path: Path) -> str`

转录音频文件。

**Parameters:**
- `audio_path` (Path): 音频文件路径

**Returns:**
- `str`: 转录文本或空字符串

**Uses:**
- OpenAI Whisper API

#### `_load_memory() -> str`

加载记忆文件。

**Returns:**
- `str`: 记忆内容或空字符串

#### `_build_system_prompt(memory: str) -> str`

构建系统提示词。

**Parameters:**
- `memory` (str): 记忆内容

**Returns:**
- `str`: 系统提示词

#### `_build_messages(context: List[Dict], prompt: str, system: str) -> List[Dict]`

构建消息列表。

**Parameters:**
- `context` (List[Dict]): 上下文消息
- `prompt` (str): 当前提示词
- `system` (str): 系统提示词

**Returns:**
- `List[Dict]`: 消息列表

#### `_build_content_with_media(prompt: str) -> Union[str, List[Dict]]`

构建包含媒体的消息内容。

**Parameters:**
- `prompt` (str): 文本提示词

**Returns:**
- `Union[str, List[Dict]]`: 文本或多模态内容

**Example Output:**
```python
[
    {"type": "text", "text": "Describe this image"},
    {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}}
]
```

#### `_call_anthropic(messages: List[Dict]) -> Dict`

调用 Anthropic API。

**Parameters:**
- `messages` (List[Dict]): 消息列表

**Returns:**
- `Dict`: 结果字典

**Features:**
- 支持工具调用
- 处理多模态输入
- 自动重试

#### `_call_openai_compatible(messages: List[Dict]) -> Dict`

调用 OpenAI 兼容 API。

**Parameters:**
- `messages` (List[Dict]): 消息列表

**Returns:**
- `Dict`: 结果字典

**Supports:**
- OpenAI
- DeepSeek
- OpenRouter
- SiliconFlow

---

## Function: `main()`

容器入口点。

**Reads:** 从 stdin 读取 JSON 输入

**Writes:** 到 stdout 输出 JSON 结果

**Example Usage:**
```bash
echo '{"prompt": "Hello", "context": [], "model_config": {}}' | python runner.py
```

---

## Media Processing

### Image Processing

```python
# 图片处理流程
1. 读取图片文件
2. Base64 编码
3. 添加到 media_files['_base64']
4. 构建多模态消息
5. 发送给 Vision 模型
```

### Audio Processing

```python
# 音频处理流程
1. 读取音频文件
2. 调用 Whisper API
3. 获取转录文本
4. 添加到 prompt
```

---

## Error Handling

所有错误都被捕获并返回错误信息：

```python
{
    "status": "error",
    "response": "",
    "error": "详细错误信息",
    "tokens": {}
}
```

常见错误：
- API 密钥无效
- 模型不可用
- 请求超时
- 工具执行失败

---

## Usage Example

```python
import json
from runner import ContainerAgent

# 创建 Agent
agent = ContainerAgent()

# 准备输入
input_data = {
    "session_id": "test",
    "prompt": "Hello, what's in this image?",
    "context": [],
    "model_config": {
        "provider": "anthropic",
        "model": "claude-3-5-sonnet-20241022",
        "api_key": "sk-..."
    },
    "media_files": [
        {"type": "image", "path": "/workspace/image.jpg"}
    ]
}

# 运行
result = agent.run(input_data)
print(json.dumps(result, indent=2))
```
