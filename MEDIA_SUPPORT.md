# MiniClaw 图片/语音支持

## 概述

MiniClaw 现已支持图片和语音消息处理，支持以下渠道：

- ✅ WeChat (itchat-uos)
- ✅ Telegram (python-telegram-bot)
- ✅ Feishu/Lark (lark-oapi)

## 功能特性

### 图片处理

1. **下载与存储**: 自动下载图片到临时文件
2. **Vision 模型支持**: 
   - Claude 3 (Sonnet/Opus) - 原生多模态
   - GPT-4 Vision - 原生多模态
   - 其他模型 - 图片信息以文本形式提供
3. **Base64 编码**: 自动将图片转换为 base64 格式传递给 Vision 模型

### 语音处理

1. **自动转录**: 使用 OpenAI Whisper API 将语音转为文字
2. **中文优化**: 针对中文语音自动选择 "zh" 语言代码
3. **临时文件**: 自动清理下载的语音文件

## 架构流程

```
用户发送图片/语音
       ↓
Channel 下载媒体文件 → 临时存储
       ↓
创建 Message (含 media_type, media_url)
       ↓
AgentOrchestrator 接收消息
       ↓
复制媒体文件到容器工作区
       ↓
ContainerAgent 处理:
   - 图片: Base64 编码 → 传递给 Vision 模型
   - 语音: Whisper API 转录 → 文本传递给 LLM
       ↓
返回响应给用户
```

## 配置说明

无需额外配置，默认启用。确保：

1. **API Key**: 配置 OpenAI API Key (用于 Whisper 转录)
2. **Vision 模型**: 使用支持视觉的模型 (如 claude-3-5-sonnet-20241022, gpt-4o)

## 使用示例

### 图片消息

用户发送图片后，AI 可以：
- 描述图片内容
- 识别图片中的文字 (OCR)
- 分析图片中的图表、公式
- 理解截图中的错误信息

### 语音消息

用户发送语音后：
1. 自动转录为文字
2. AI 基于转录内容回复
3. 支持中文、英文等多种语言

## 技术细节

### 文件格式支持

| 渠道 | 图片格式 | 语音格式 |
|------|----------|----------|
| WeChat | JPG | MP3 |
| Telegram | JPG/PNG | OGG |
| Feishu | JPG | MP4 |

### 临时文件管理

- 下载位置: 系统临时目录
- 命名规则: `{channel}_{msg_id}.{ext}`
- 自动清理: 处理完成后删除

### 错误处理

- 下载失败: 记录错误，跳过处理
- 转录失败: 返回 "无法转录语音"
- 编码失败: 继续处理，但不含图片内容

## 依赖项

```
# Core
anthropic >= 0.20.0
openai >= 1.0.0

# Channels
itchat-uos >= 1.5.0      # WeChat
python-telegram-bot      # Telegram
lark-oapi                # Feishu
```

## 未来扩展

- [ ] 视频消息支持
- [ ] 文件/文档处理 (PDF, DOCX)
- [ ] 批量图片处理
- [ ] 图片生成 (DALL-E, Stable Diffusion)
- [ ] 语音合成 (Text-to-Speech)
