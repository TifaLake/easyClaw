# Core Providers Module API Documentation

## Module: `core/providers.py`

LLM 提供商抽象层，支持多厂商模型调用。

---

## Data Classes

### `ToolCall`

工具调用数据类。

```python
@dataclass
class ToolCall:
    name: str           # 工具名称
    arguments: Dict     # 参数字典
    id: Optional[str]   # 调用ID
```

---

### `LLMResponse`

LLM 响应数据类。

```python
@dataclass
class LLMResponse:
    content: str                    # 响应内容
    model: str                      # 使用的模型
    provider: str                   # 提供商
    input_tokens: int = 0           # 输入token数
    output_tokens: int = 0          # 输出token数
    tool_calls: List[ToolCall] = field(default_factory=list)  # 工具调用
    raw_response: Any = None        # 原始响应
```

**Methods:**

#### `has_tool_calls() -> bool`

检查是否包含工具调用。

---

## Abstract Class: `BaseProvider`

LLM 提供商基类。

### Constructor

#### `__init__(api_key: str, api_base: Optional[str] = None, **kwargs)`

初始化提供商。

**Parameters:**
- `api_key` (str): API 密钥
- `api_base` (Optional[str]): 自定义 API 基础 URL
- `**kwargs`: 额外参数

---

### Abstract Methods

#### `async chat(messages: List[Dict], model: str, tools: Optional[List[Dict]] = None, **kwargs) -> LLMResponse`

发送聊天请求。

**Parameters:**
- `messages` (List[Dict]): 消息列表
  ```python
  [{"role": "user", "content": "Hello"}]
  ```
- `model` (str): 模型名称
- `tools` (Optional[List[Dict]]): 可用工具列表
- `**kwargs`: 额外参数

**Returns:**
- `LLMResponse`: 响应对象

#### `_default_base() -> str`

获取默认 API 基础 URL。

**Returns:**
- `str`: API URL

---

## Class: `AnthropicProvider`

Anthropic (Claude) 提供商实现。

### Methods

#### `async chat(messages, model, tools=None, temperature=0.7, max_tokens=4096) -> LLMResponse`

调用 Claude API。

**Features:**
- 支持工具调用
- 自动处理消息格式转换
- 支持 system prompt

**Supported Models:**
- claude-3-opus-20240229
- claude-3-sonnet-20240229
- claude-3-5-sonnet-20241022
- claude-3-haiku-20240307

---

## Class: `OpenAIProvider`

OpenAI 提供商实现。

### Methods

#### `async chat(messages, model, tools=None, temperature=0.7, max_tokens=4096) -> LLMResponse`

调用 OpenAI API。

**Supported Models:**
- gpt-4o
- gpt-4o-mini
- gpt-4-turbo
- gpt-4
- gpt-3.5-turbo

---

## Class: `DeepSeekProvider`

DeepSeek 提供商实现（继承 OpenAIProvider）。

**API Base:** https://api.deepseek.com/v1

**Supported Models:**
- deepseek-chat
- deepseek-coder

---

## Class: `OpenRouterProvider`

OpenRouter 提供商实现（继承 OpenAIProvider）。

**API Base:** https://openrouter.ai/api/v1

**Features:**
- 统一接口访问多个模型
- 支持额外 headers

---

## Class: `SiliconFlowProvider`

SiliconFlow 提供商实现（继承 OpenAIProvider）。

**API Base:** https://api.siliconflow.cn/v1

---

## Class: `ProviderManager`

提供商管理器，管理多个 LLM 提供商。

### Constructor

#### `__init__()`

初始化管理器。

---

### Class Attributes

#### `PROVIDERS: Dict[str, Type[BaseProvider]]`

可用提供商注册表。

```python
{
    "anthropic": AnthropicProvider,
    "openai": OpenAIProvider,
    "deepseek": DeepSeekProvider,
    "openrouter": OpenRouterProvider,
    "siliconflow": SiliconFlowProvider,
}
```

---

### Methods

#### `register_provider(name: str, api_key: str, api_base: Optional[str] = None, **kwargs) -> BaseProvider`

注册并配置提供商。

**Parameters:**
- `name` (str): 提供商名称
- `api_key` (str): API 密钥
- `api_base` (Optional[str]): 自定义 API URL
- `**kwargs`: 额外配置

**Returns:**
- `BaseProvider`: 提供商实例

**Raises:**
- `ValueError`: 未知的提供商名称

**Example:**
```python
manager = ProviderManager()
provider = manager.register_provider(
    name="anthropic",
    api_key="sk-...",
    temperature=0.7
)
```

#### `get_provider(name: str) -> Optional[BaseProvider]`

获取已注册的提供商。

**Parameters:**
- `name` (str): 提供商名称

**Returns:**
- `Optional[BaseProvider]`: 提供商实例或 None

#### `get_or_create_provider(name: str, **config) -> BaseProvider`

获取现有提供商或创建新提供商。

**Parameters:**
- `name` (str): 提供商名称
- `**config`: 配置参数

**Returns:**
- `BaseProvider`: 提供商实例

#### `list_providers() -> List[str]`

列出所有可用提供商名称。

**Returns:**
- `List[str]`: 提供商名称列表

#### `list_configured() -> List[str]`

列出已配置的提供商名称。

**Returns:**
- `List[str]`: 已配置提供商名称列表

#### `detect_provider_from_model(model: str) -> Optional[str]`

从模型名称自动检测提供商。

**Parameters:**
- `model` (str): 模型名称

**Returns:**
- `Optional[str]`: 提供商名称或 None

**Detection Rules:**
| 模型前缀 | 提供商 |
|---------|-------|
| claude-* | anthropic |
| gpt-*, o1-* | openai |
| deepseek-* | deepseek |

**Example:**
```python
provider = ProviderManager.detect_provider_from_model("claude-3-opus")
# Returns: "anthropic"
```

#### `async chat_with_fallback(messages: List[Dict], model: str, providers: List[str], **kwargs) -> LLMResponse`

带_fallback的聊天请求。

**Parameters:**
- `messages` (List[Dict]): 消息列表
- `model` (str): 模型名称
- `providers` (List[str]): 提供商优先级列表
- `**kwargs`: 额外参数

**Returns:**
- `LLMResponse`: 响应对象

**Behavior:**
- 按顺序尝试每个提供商
- 如果失败则尝试下一个
- 全部失败则抛出异常

---

## Usage Example

```python
import asyncio
from core.providers import ProviderManager

async def main():
    manager = ProviderManager()
    
    # 注册多个提供商
    manager.register_provider("anthropic", api_key="sk-ant-...")
    manager.register_provider("openai", api_key="sk-...")
    
    # 获取提供商
    provider = manager.get_provider("anthropic")
    
    # 发送请求
    response = await provider.chat(
        messages=[{"role": "user", "content": "Hello"}],
        model="claude-3-5-sonnet-20241022"
    )
    
    print(response.content)
    print(f"Tokens: {response.input_tokens} / {response.output_tokens}")
    
    # 自动检测提供商
    provider_name = ProviderManager.detect_provider_from_model("gpt-4o")
    print(f"Provider: {provider_name}")  # "openai"

asyncio.run(main())
```
