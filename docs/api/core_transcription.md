# Core Transcription Module API Documentation

## Module: `core/transcription.py`

语音转文字功能，支持多种提供商。

---

## Abstract Class: `TranscriptionProvider`

转录提供商基类。

### Abstract Methods

#### `transcribe(audio_path: str, language: Optional[str] = None) -> Optional[str]`

转录音频文件。

**Parameters:**
- `audio_path` (str): 音频文件路径
- `language` (Optional[str]): 语言代码 ("zh"/"en"/...)

**Returns:**
- `Optional[str]`: 转录文本或 None

---

## Class: `OpenAIWhisperProvider`

OpenAI Whisper 实现。

### Constructor

#### `__init__(api_key: str, api_base: Optional[str] = None)`

初始化提供商。

**Parameters:**
- `api_key` (str): OpenAI API 密钥
- `api_base` (Optional[str]): 自定义 API URL

---

### Methods

#### `transcribe(audio_path: str, language: Optional[str] = None) -> Optional[str]`

转录音频。

**Parameters:**
- `audio_path` (str): 音频文件路径
- `language` (Optional[str]): 语言代码

**Returns:**
- `Optional[str]`: 转录文本

**Supported Languages:**
| 代码 | 语言 |
|-----|-----|
| zh | 中文 |
| en | 英语 |
| ja | 日语 |
| ko | 韩语 |
| es | 西班牙语 |
| fr | 法语 |
| de | 德语 |

**Example:**
```python
provider = OpenAIWhisperProvider(api_key="sk-...")
text = provider.transcribe("/tmp/audio.mp3", language="zh")
print(text)  # "你好，这是一个测试"
```

---

## Class: `GroqWhisperProvider`

Groq Whisper 实现（更快更便宜）。

### Constructor

#### `__init__(api_key: str, api_base: str = "https://api.groq.com/openai/v1")`

初始化提供商。

**Parameters:**
- `api_key` (str): Groq API 密钥
- `api_base` (str): API 基础 URL

---

## Class: `LocalWhisperProvider`

本地 Whisper 实现（无需 API）。

### Constructor

#### `__init__(model_size: str = "base")`

初始化本地模型。

**Parameters:**
- `model_size` (str): 模型大小 ("tiny"/"base"/"small"/"medium"/"large")

**Model Characteristics:**
| 模型 | 大小 | 速度 | 准确度 |
|-----|-----|-----|-------|
| tiny | 39 MB | 最快 | 一般 |
| base | 74 MB | 快 | 良好 |
| small | 244 MB | 中等 | 较好 |
| medium | 769 MB | 慢 | 好 |
| large | 1550 MB | 最慢 | 最好 |

---

## Class: `TranscriptionManager`

转录管理器，管理多个提供商。

### Constructor

#### `__init__()`

初始化管理器。

---

### Methods

#### `add_provider(name: str, provider: TranscriptionProvider) -> None`

添加提供商。

**Parameters:**
- `name` (str): 提供商名称
- `provider` (TranscriptionProvider): 提供商实例

#### `set_default_provider(name: str) -> None`

设置默认提供商。

**Parameters:**
- `name` (str): 提供商名称

#### `transcribe(audio_path: str, provider: Optional[str] = None, language: Optional[str] = None) -> Optional[str]`

转录音频（使用默认或指定提供商）。

**Parameters:**
- `audio_path` (str): 音频文件路径
- `provider` (Optional[str]): 指定提供商名称
- `language` (Optional[str]): 语言代码

**Returns:**
- `Optional[str]`: 转录文本

---

## Function: `setup_transcription(config: Dict) -> TranscriptionManager`

根据配置创建转录管理器。

**Parameters:**
- `config` (Dict): 配置字典

**Returns:**
- `TranscriptionManager`: 配置好的管理器

**Example Config:**
```python
{
    "transcription": {
        "provider": "openai",  # 或 "groq", "local"
        "api_key": "sk-...",
        "api_base": "...",     # 可选
        "model_size": "base"   # 本地模型用
    }
}
```

---

## Usage Example

```python
from core.transcription import (
    OpenAIWhisperProvider,
    GroqWhisperProvider,
    TranscriptionManager
)

# 单提供商
provider = OpenAIWhisperProvider(api_key="sk-...")
text = provider.transcribe("/tmp/audio.mp3", language="zh")

# 多提供商管理
manager = TranscriptionManager()
manager.add_provider("openai", OpenAIWhisperProvider(api_key="sk-..."))
manager.add_provider("groq", GroqWhisperProvider(api_key="gsk-..."))
manager.set_default_provider("groq")

text = manager.transcribe("/tmp/audio.mp3", language="zh")

# 指定提供商
text = manager.transcribe("/tmp/audio.mp3", provider="openai", language="en")
```

---

## Audio Format Support

Whisper 支持以下格式：
- mp3
- mp4
- mpeg
- mpga
- m4a
- wav
- webm

**Recommendation:**
- 推荐使用 mp3 格式
- 采样率 16kHz
- 单声道
