# Channels Module API Documentation

## Module: `channels/`

消息渠道适配器，支持多种 IM 平台。

---

## Base Module: `channels/base.py`

### Abstract Class: `BaseChannel`

渠道基类，定义通用接口。

#### Constructor

##### `__init__(config: Dict[str, Any])`

初始化渠道。

**Parameters:**
- `config` (Dict[str, Any]): 渠道配置
  ```python
  {
      "allowed_groups": [],      # 允许的群组列表
      "allowed_users": [],       # 允许的用户列表
      "custom_key": "value"      # 其他配置
  }
  ```

**Attributes:**
- `allowed_groups` (List[str]): 允许的群组列表
- `allowed_users` (List[str]): 允许的用户列表

---

#### Abstract Methods

##### `async start(on_message: Callable[[Dict], Awaitable[str]]) -> None`

启动渠道。

**Parameters:**
- `on_message` (Callable): 消息处理回调函数
  ```python
  async def on_message(msg: Dict) -> str:
      # 处理消息，返回回复
      return "Reply"
  ```

**Behavior:**
- 连接到消息平台
- 开始监听消息
- 收到消息时调用 on_message

##### `async send_message(chat_id: str, content: str) -> bool`

发送消息。

**Parameters:**
- `chat_id` (str): 聊天ID
- `content` (str): 消息内容

**Returns:**
- `bool`: 是否发送成功

---

#### Protected Methods

##### `is_group_allowed(group_name: str) -> bool`

检查组是否允许。

**Parameters:**
- `group_name` (str): 群组名称

**Returns:**
- `bool`: 是否允许

**Logic:**
- 如果 allowed_groups 为空，允许所有
- 否则检查是否在列表中

##### `is_user_allowed(user_id: str) -> bool`

检查用户是否允许。

**Parameters:**
- `user_id` (str): 用户ID

**Returns:**
- `bool`: 是否允许

**Logic:**
- 如果 allowed_users 为空，允许所有
- 否则检查是否在列表中

---

## WeChat Channel: `channels/wechat.py`

### Class: `WeChatChannel`

微信渠道实现（使用 itchat-uos）。

#### Constructor

##### `__init__(config: Dict[str, Any])`

初始化微信渠道。

**Config Options:**
```python
{
    "nickname": "MiniClaw",           # Bot 昵称（用于@识别）
    "require_at_in_group": True,       # 群组是否需要@才回复
    "allowed_groups": [],              # 允许的群组
    "allowed_users": [],               # 允许的用户
    "qr_callback": None                # 二维码回调函数
}
```

---

#### Methods

##### `async start(on_message: Callable) -> None`

启动微信客户端。

**Behavior:**
1. 加载 itchat 库
2. 显示登录二维码
3. 等待扫码登录
4. 注册消息处理器
5. 开始运行

**Note:** 首次登录需要手机扫码

---

#### Private Methods

##### `_login()`

执行登录流程。

**Features:**
- 显示二维码
- 等待扫码
- 保存登录状态（热重载）

##### `_register_handlers()`

注册消息处理器。

**Handlers:**
- 群聊文本消息
- 私聊文本消息
- 群聊图片消息
- 私聊图片消息
- 群聊语音消息
- 私聊语音消息

##### `async _handle_message(msg: Dict, is_group: bool) -> None`

处理文本消息。

**Parameters:**
- `msg` (Dict): 消息对象
- `is_group` (bool): 是否群聊

**Processing:**
1. 检查是否来自自己
2. 检查群组/用户允许列表
3. 检查是否需要@（群聊）
4. 移除@昵称
5. 创建消息字典
6. 调用 on_message
7. 发送回复

**Message Format:**
```python
{
    "id": "msg-id",
    "channel": "wechat",
    "chat_id": "wxid_...",          # 群ID或用户ID
    "sender_id": "wxid_...",        # 发送者ID
    "sender_name": "张三",          # 发送者昵称
    "content": "消息内容",
    "timestamp": datetime.now(),
    "is_from_me": False,
    "group_name": "群名称"          # 群聊时有
}
```

##### `async _handle_media(msg: Dict, is_group: bool, media_type: str) -> None`

处理媒体消息。

**Parameters:**
- `msg` (Dict): 消息对象
- `is_group` (bool): 是否群聊
- `media_type` (str): 媒体类型 ("image"/"audio")

**Processing:**
1. 下载媒体文件
2. 保存到临时目录
3. 创建消息字典（含 media_type, media_url）
4. 调用 on_message
5. 发送回复
6. 清理临时文件

---

## Telegram Channel: `channels/telegram.py`

### Class: `TelegramChannel`

Telegram 渠道实现。

#### Constructor

##### `__init__(config: Dict[str, Any])`

初始化 Telegram 渠道。

**Config Options:**
```python
{
    "token": "bot-token",              # Bot Token
    "allowed_chats": [],               # 允许的聊天ID
    "allowed_users": [],               # 允许的用户ID
    "bot_username": ""                 # Bot 用户名（自动获取）
}
```

---

#### Methods

##### `async start(on_message: Callable) -> None`

启动 Telegram Bot。

**Behavior:**
1. 创建 Application
2. 获取 Bot 信息
3. 注册消息处理器
4. 开始轮询

##### `async send_message(chat_id: str, content: str) -> bool`

发送消息。

**Parameters:**
- `chat_id` (str): 聊天ID
- `content` (str): 消息内容

**Note:** 内容超过 4000 字符会自动截断

---

#### Private Methods

##### `async _handle_message(update, context) -> None`

处理文本消息。

**Processing:**
1. 验证聊天/用户允许列表
2. 检查是否被@或回复
3. 创建消息字典
4. 调用 on_message
5. 回复消息

##### `async _handle_photo(update, context) -> None`

处理图片消息。

**Processing:**
1. 获取最大尺寸图片
2. 下载图片
3. 创建消息字典
4. 调用 on_message

##### `async _handle_voice(update, context) -> None`

处理语音消息。

**Processing:**
1. 下载语音文件
2. 创建消息字典
3. 调用 on_message

---

## Feishu Channel: `channels/feishu.py`

### Class: `FeishuChannel`

飞书渠道实现。

#### Constructor

##### `__init__(config: Dict[str, Any])`

初始化飞书渠道。

**Config Options:**
```python
{
    "app_id": "cli_...",               # 应用ID
    "app_secret": "...",               # 应用密钥
    "encrypt_key": "",                 # 加密密钥（可选）
    "verification_token": "",          # 验证 Token（可选）
    "bot_name": "MiniClaw",            # Bot 名称
    "allowed_chats": [],               # 允许的聊天ID
    "allowed_users": []                # 允许的用户ID
}
```

---

#### Methods

##### `async start(on_message: Callable) -> None`

启动飞书客户端。

**Behavior:**
1. 创建 Lark 客户端
2. 获取 Bot 信息
3. 注册事件处理器
4. 启动 WebSocket 连接

##### `async send_message(chat_id: str, content: str) -> bool`

发送消息。

**Parameters:**
- `chat_id` (str): 聊天ID
- `content` (str): 消息内容

---

#### Private Methods

##### `async _handle_event(data) -> None`

处理飞书事件。

**Processing:**
1. 解析事件数据
2. 验证来源
3. 检查@提及
4. 根据消息类型分发处理

##### `async _download_image(image_key: str, msg_id: str) -> str`

下载图片资源。

**Parameters:**
- `image_key` (str): 图片 key
- `msg_id` (str): 消息ID

**Returns:**
- `str`: 本地文件路径

##### `async _download_audio(file_key: str, msg_id: str) -> str`

下载音频资源。

**Parameters:**
- `file_key` (str): 文件 key
- `msg_id` (str): 消息ID

**Returns:**
- `str`: 本地文件路径

---

## Channel Comparison

| 功能 | WeChat | Telegram | Feishu |
|-----|--------|----------|--------|
| 私聊 | ✓ | ✓ | ✓ |
| 群聊 | ✓ | ✓ | ✓ |
| @提及 | ✓ | ✓ | ✓ |
| 图片 | ✓ | ✓ | ✓ |
| 语音 | ✓ | ✓ | ✓ |
| 允许列表 | ✓ | ✓ | ✓ |
| 官方 API | ✗ | ✓ | ✓ |
| 稳定性 | 中 | 高 | 高 |

---

## Usage Example

```python
import asyncio
from channels.wechat import WeChatChannel

async def handle_message(msg):
    print(f"[{msg['channel']}] {msg['sender_name']}: {msg['content']}")
    return f"收到: {msg['content']}"

async def main():
    config = {
        "nickname": "MiniClaw",
        "require_at_in_group": True,
        "allowed_groups": ["Test Group"]
    }
    
    channel = WeChatChannel(config)
    await channel.start(handle_message)

asyncio.run(main())
```
