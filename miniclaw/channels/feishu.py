"""
Feishu (Lark) channel using official SDK.
Supports bot mentions and group chats.
"""

import asyncio
import json
import uuid
from datetime import datetime
from typing import Dict, Any

from .base import BaseChannel

# Lazy imports
lark = None
P2ImMessageReceiveV1 = None


def _import_lark():
    """Lazy import lark sdk."""
    global lark, P2ImMessageReceiveV1
    try:
        import lark_oapi as lark
        from lark_oapi.api.im.v1 import P2ImMessageReceiveV1 as _P2
        P2ImMessageReceiveV1 = _P2
        return lark
    except ImportError:
        raise ImportError(
            "Feishu channel requires 'lark-oapi'. "
            "Install with: pip install lark-oapi"
        )


class FeishuChannel(BaseChannel):
    """Feishu (Lark) channel implementation."""
    
    name = "feishu"
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.app_id = config.get("app_id", "")
        self.app_secret = config.get("app_secret", "")
        self.encrypt_key = config.get("encrypt_key", "")
        self.verification_token = config.get("verification_token", "")
        self.allowed_users = config.get("allowed_users", [])
        self.allowed_chats = config.get("allowed_chats", [])
        self.bot_name = config.get("bot_name", "MiniClaw")
        
        self._lark = None
        self._client = None
        self._ws_client = None
        self._bot_id = None
    
    async def start(self, on_message) -> None:
        """Start Feishu event receiver."""
        if not self.app_id or not self.app_secret:
            raise ValueError("Feishu requires app_id and app_secret")
        
        self._message_handler = on_message
        self._lark = _import_lark()
        
        # Create client
        self._client = self._lark.Client.builder() \
            .app_id(self.app_id) \
            .app_secret(self.app_secret) \
            .build()
        
        # Get bot info
        await self._get_bot_info()
        
        # Event handler
        async def handle_event(data):
            await self._handle_event(data)
        
        # Create websocket client
        event_dispatcher = self._lark.EventDispatcher.builder() \
            .register_p2_im_message_receive_v1(handle_event) \
            .build()
        
        self._ws_client = self._lark.WebsocketClient.builder() \
            .app_id(self.app_id) \
            .app_secret(self.app_secret) \
            .event_handler(event_dispatcher) \
            .build()
        
        self._running = True
        
        print(f"[Feishu] Starting bot: {self.bot_name}")
        
        # Start receiving events (blocking)
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, self._ws_client.start)
    
    async def _get_bot_info(self):
        """Get bot information."""
        try:
            from lark_oapi.api.bot.v2 import GetBotInfoRequest
            
            request = GetBotInfoRequest.builder().build()
            response = self._client.bot.v2.bot_info.get(request)
            
            if response.success():
                self._bot_id = response.data.bot.open_id
                self.bot_name = response.data.bot.app_name
                print(f"[Feishu] Bot info: {self.bot_name} ({self._bot_id})")
        except Exception as e:
            print(f"[Feishu] Failed to get bot info: {e}")
    
    async def _handle_event(self, data):
        """Handle Feishu message event."""
        try:
            if not data or not data.event:
                return
            
            event = data.event
            message = event.message
            sender = event.sender
            
            # Skip messages from self
            if sender.sender_type == "bot":
                return
            
            # Get chat info
            chat_type = message.chat_type  # "p2p" or "group"
            chat_id = message.chat_id
            
            # Check chat allowlist
            if not self.is_group_allowed(chat_id):
                return
            
            # Check user allowlist
            user_id = sender.sender_id.open_id
            if not self.is_user_allowed(user_id):
                return
            
            # Parse message content based on message type
            msg_type = message.message_type
            content = json.loads(message.content)
            
            # For group chats, check if bot is mentioned
            if chat_type == "group":
                mentions = message.mentions or []
                bot_mentioned = any(
                    m.name == self.bot_name or m.id.open_id == self._bot_id
                    for m in mentions
                )
                
                if not bot_mentioned:
                    return  # Not mentioned in group
            
            # Handle different message types
            if msg_type == "text":
                text = content.get("text", "")
                # Remove @ mention from content
                if chat_type == "group":
                    for mention in mentions:
                        text = text.replace(f"@{mention.name}", "").strip()
                
                if not text.strip():
                    return
                
                msg_obj = {
                    "id": message.message_id,
                    "channel": "feishu",
                    "chat_id": chat_id,
                    "sender_id": user_id,
                    "sender_name": sender.sender_id.name or user_id[:8],
                    "content": text,
                    "timestamp": datetime.fromtimestamp(int(message.create_time) / 1000),
                    "is_from_me": False,
                }
                
            elif msg_type == "image":
                # Handle image message
                image_key = content.get("image_key", "")
                if not image_key:
                    return
                
                # Download image
                print(f"[Feishu] Downloading image from {sender.sender_id.name or user_id[:8]}...")
                image_path = await self._download_image(image_key, message.message_id)
                if not image_path:
                    return
                
                msg_obj = {
                    "id": message.message_id,
                    "channel": "feishu",
                    "chat_id": chat_id,
                    "sender_id": user_id,
                    "sender_name": sender.sender_id.name or user_id[:8],
                    "content": content.get("caption", "") or "[用户发送了图片]",
                    "timestamp": datetime.fromtimestamp(int(message.create_time) / 1000),
                    "is_from_me": False,
                    "media_type": "image",
                    "media_url": image_path,
                }
                
            elif msg_type == "audio":
                # Handle audio/voice message
                file_key = content.get("file_key", "")
                if not file_key:
                    return
                
                # Download audio
                print(f"[Feishu] Downloading audio from {sender.sender_id.name or user_id[:8]}...")
                audio_path = await self._download_audio(file_key, message.message_id)
                if not audio_path:
                    return
                
                msg_obj = {
                    "id": message.message_id,
                    "channel": "feishu",
                    "chat_id": chat_id,
                    "sender_id": user_id,
                    "sender_name": sender.sender_id.name or user_id[:8],
                    "content": "[用户发送了语音]",
                    "timestamp": datetime.fromtimestamp(int(message.create_time) / 1000),
                    "is_from_me": False,
                    "media_type": "audio",
                    "media_url": audio_path,
                }
            else:
                # Unsupported message type
                return
            
            print(f"[Feishu] Message from {msg_obj['sender_name']}: {msg_obj['content'][:50]}...")
            
            # Process
            response = await self._message_handler(msg_obj)
            
            # Reply
            if response:
                await self.send_message(chat_id, response)
                
        except Exception as e:
            print(f"[Feishu] Error handling event: {e}")
            import traceback
            traceback.print_exc()
    
    async def _download_image(self, image_key: str, msg_id: str) -> str:
        """Download image from Feishu to temp file."""
        try:
            from lark_oapi.api.im.v1 import GetMessageResourceRequest
            
            request = GetMessageResourceRequest.builder() \
                .message_id(msg_id) \
                .file_key(image_key) \
                .type("image") \
                .build()
            
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                self._client.im.v1.message_resource.get,
                request
            )
            
            if response.success():
                import tempfile
                import os
                
                temp_dir = tempfile.gettempdir()
                image_path = os.path.join(temp_dir, f"feishu_{msg_id}.jpg")
                
                with open(image_path, 'wb') as f:
                    f.write(response.file.read())
                
                return image_path
            else:
                print(f"[Feishu] Failed to download image: {response.msg}")
                return ""
                
        except Exception as e:
            print(f"[Feishu] Error downloading image: {e}")
            return ""
    
    async def _download_audio(self, file_key: str, msg_id: str) -> str:
        """Download audio from Feishu to temp file."""
        try:
            from lark_oapi.api.im.v1 import GetMessageResourceRequest
            
            request = GetMessageResourceRequest.builder() \
                .message_id(msg_id) \
                .file_key(file_key) \
                .type("file") \
                .build()
            
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                self._client.im.v1.message_resource.get,
                request
            )
            
            if response.success():
                import tempfile
                import os
                
                temp_dir = tempfile.gettempdir()
                audio_path = os.path.join(temp_dir, f"feishu_{msg_id}.mp4")
                
                with open(audio_path, 'wb') as f:
                    f.write(response.file.read())
                
                return audio_path
            else:
                print(f"[Feishu] Failed to download audio: {response.msg}")
                return ""
                
        except Exception as e:
            print(f"[Feishu] Error downloading audio: {e}")
            return ""
    
    async def send_message(self, chat_id: str, content: str) -> bool:
        """Reply to a message."""
        try:
            from lark_oapi.api.im.v1 import CreateMessageRequest, CreateMessageRequestBody
            
            request = CreateMessageRequest.builder() \
                .receive_id_type("chat_id") \
                .receive_id(chat_id) \
                .request_body(CreateMessageRequestBody.builder()
                    .msg_type("text")
                    .content(json.dumps({"text": content}))
                    .build()
                ).build()
            
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                self._client.im.v1.message.create,
                request
            )
            
            if response.success():
                return True
            else:
                print(f"[Feishu] Failed to send: {response.msg}")
                return False
                
        except Exception as e:
            print(f"[Feishu] Error sending message: {e}")
            return False
    
    async def stop(self) -> None:
        """Stop Feishu client."""
        self._running = False
        if self._ws_client:
            try:
                self._ws_client.stop()
            except:
                pass
