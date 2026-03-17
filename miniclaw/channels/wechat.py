"""
WeChat channel using itchat-uos (Unofficial OS protocol).
Supports both personal WeChat and group chats.

Note: Requires WeChat account with QR code login.
"""

import asyncio
import uuid
import threading
from datetime import datetime
from typing import Dict, Any

from .base import BaseChannel

# itchat imports will be done in try/except
itchat = None
TEXT = None
PICTURE = None
RECORDING = None


def _import_itchat():
    """Lazy import itchat to avoid import errors if not installed."""
    global itchat, TEXT, PICTURE, RECORDING
    try:
        import itchat
        from itchat.content import TEXT as _TEXT, PICTURE as _PICTURE, RECORDING as _RECORDING
        TEXT = _TEXT
        PICTURE = _PICTURE
        RECORDING = _RECORDING
        return itchat
    except ImportError:
        raise ImportError(
            "WeChat channel requires 'itchat-uos'. "
            "Install with: pip install itchat-uos"
        )


class WeChatChannel(BaseChannel):
    """WeChat channel implementation using itchat-uos."""
    
    name = "wechat"
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.qr_callback = config.get("qr_callback")
        self.allowed_groups = config.get("allowed_groups", [])
        self.allowed_users = config.get("allowed_users", [])
        self.require_at_in_group = config.get("require_at_in_group", True)
        self.nickname = config.get("nickname", "MiniClaw")  # Bot's nickname
        
        self._itchat = None
        self._my_username = None
        self._login_event = threading.Event()
    
    async def start(self, on_message) -> None:
        """Start WeChat client."""
        self._message_handler = on_message
        self._itchat = _import_itchat()
        
        # Configure itchat
        loop = asyncio.get_event_loop()
        
        # Login (blocking in thread)
        await loop.run_in_executor(
            None,
            self._login
        )
        
        # Register handlers
        self._register_handlers()
        
        self._running = True
        
        # Run in executor (itchat is blocking)
        await loop.run_in_executor(None, self._itchat.run)
    
    def _login(self):
        """Login to WeChat."""
        # QR callback
        def qr_callback(uuid, status, qrcode):
            if status == '0':
                # Save QR code
                qr_path = self.workspace / "wechat_qr.png" if hasattr(self, 'workspace') else "wechat_qr.png"
                with open(qr_path, 'wb') as f:
                    f.write(qrcode)
                print(f"\n[WeChat] QR code saved to {qr_path}")
                print("[WeChat] Please scan with WeChat to login\n")
                
                if self.qr_callback:
                    self.qr_callback(qr_path)
        
        # Login callback
        def login_callback():
            self._my_username = self._itchat.get_friends()[0]['UserName']
            print("[WeChat] Login successful!")
            self._login_event.set()
        
        # Auto-login with hot reload
        self._itchat.auto_login(
            hotReload=True,
            qrCallback=qr_callback,
            loginCallback=login_callback
        )
        
        # Wait for login
        self._login_event.wait(timeout=120)
    
    def _register_handlers(self):
        """Register message handlers."""
        
        @self._itchat.msg_register(TEXT, isGroupChat=True)
        def handle_group_text(msg):
            asyncio.create_task(self._handle_message(msg, is_group=True))
        
        @self._itchat.msg_register(TEXT, isGroupChat=False)
        def handle_private_text(msg):
            asyncio.create_task(self._handle_message(msg, is_group=False))
        
        # Picture/Video messages
        @self._itchat.msg_register(PICTURE, isGroupChat=True)
        def handle_group_pic(msg):
            asyncio.create_task(self._handle_media(msg, is_group=True, media_type="image"))
        
        @self._itchat.msg_register(PICTURE, isGroupChat=False)
        def handle_private_pic(msg):
            asyncio.create_task(self._handle_media(msg, is_group=False, media_type="image"))
        
        # Voice messages
        @self._itchat.msg_register(RECORDING, isGroupChat=True)
        def handle_group_voice(msg):
            asyncio.create_task(self._handle_media(msg, is_group=True, media_type="audio"))
        
        @self._itchat.msg_register(RECORDING, isGroupChat=False)
        def handle_private_voice(msg):
            asyncio.create_task(self._handle_media(msg, is_group=False, media_type="audio"))
    
    async def _handle_message(self, msg: Dict, is_group: bool):
        """Process incoming WeChat message."""
        try:
            # Extract message info
            from_user = msg.get('FromUserName', '')
            actual_sender = msg.get('ActualNickName', '')
            if not actual_sender:
                # Try to get from member list
                actual_sender = msg.get('ActualUserName', '')
            
            content = msg.get('Content', '')
            msg_id = msg.get('MsgId', str(uuid.uuid4()))
            
            # Skip messages from self
            if msg.get('FromUserName') == self._my_username:
                return
            
            # Get group info if in group
            group_name = ""
            if is_group:
                group_info = msg.get('User', {})
                group_name = group_info.get('NickName', '')
                
                # Check group allowlist
                if not self.is_group_allowed(group_name):
                    return
                
                # Check for @ mention
                is_at_me = msg.get('IsAt') or f"@{self.nickname}" in content
                
                if self.require_at_in_group and not is_at_me:
                    return  # Not mentioned, ignore
                
                # Remove @ mention from content
                if f"@{self.nickname}" in content:
                    content = content.replace(f"@{self.nickname}", "").strip()
                if "@" in content.split()[0] if content else False:
                    # Remove first @username
                    parts = content.split(" ", 1)
                    if len(parts) > 1:
                        content = parts[1]
                    else:
                        content = ""
            else:
                # Private chat - check user allowlist
                if not self.is_user_allowed(from_user):
                    return
            
            # Skip empty messages
            if not content.strip():
                return
            
            # Create message object
            message = {
                "id": msg_id,
                "channel": "wechat",
                "chat_id": from_user,
                "sender_id": actual_sender or from_user,
                "sender_name": actual_sender or "Unknown",
                "content": content,
                "timestamp": datetime.now(),
                "is_from_me": False,
                "group_name": group_name,
            }
            
            print(f"[WeChat] Message from {message['sender_name']} in {group_name or 'private'}: {content[:50]}...")
            
            # Process through agent
            response = await self._message_handler(message)
            
            # Send response
            if response:
                await self.send_message(from_user, response)
                
        except Exception as e:
            print(f"[WeChat] Error handling message: {e}")
    
    async def _handle_media(self, msg: Dict, is_group: bool, media_type: str):
        """Process incoming media message (image or audio)."""
        try:
            from_user = msg.get('FromUserName', '')
            actual_sender = msg.get('ActualNickName', '') or msg.get('ActualUserName', '')
            msg_id = msg.get('MsgId', str(uuid.uuid4()))
            
            # Skip messages from self
            if msg.get('FromUserName') == self._my_username:
                return
            
            # Get group info
            group_name = ""
            if is_group:
                group_info = msg.get('User', {})
                group_name = group_info.get('NickName', '')
                
                if not self.is_group_allowed(group_name):
                    return
                
                # Check for @ mention (only for audio with text)
                is_at_me = msg.get('IsAt') or f"@{self.nickname}" in str(msg.get('Content', ''))
                if self.require_at_in_group and not is_at_me and media_type == "audio":
                    return
            else:
                if not self.is_user_allowed(from_user):
                    return
            
            # Download media
            print(f"[WeChat] Downloading {media_type} from {actual_sender}...")
            
            # Get download function
            if media_type == "image":
                download_fn = msg.get('Download', lambda: None)
                file_ext = "jpg"
            else:  # audio
                download_fn = msg.get('Download', lambda: None)
                file_ext = "mp3"
            
            # Download
            loop = asyncio.get_event_loop()
            file_data = await loop.run_in_executor(None, download_fn)
            
            if not file_data:
                print(f"[WeChat] Failed to download {media_type}")
                return
            
            # Save to temp file
            import tempfile
            import os
            
            temp_dir = tempfile.gettempdir()
            media_path = os.path.join(temp_dir, f"wechat_{msg_id}.{file_ext}")
            
            with open(media_path, 'wb') as f:
                f.write(file_data)
            
            print(f"[WeChat] {media_type.capitalize()} saved to {media_path}")
            
            # Create message with media info
            content_prefix = "[用户发送了图片]" if media_type == "image" else "[用户发送了语音]"
            
            message = {
                "id": msg_id,
                "channel": "wechat",
                "chat_id": from_user,
                "sender_id": actual_sender or from_user,
                "sender_name": actual_sender or "Unknown",
                "content": content_prefix,
                "timestamp": datetime.now(),
                "is_from_me": False,
                "group_name": group_name,
                "media_type": media_type,
                "media_url": media_path,
            }
            
            # Process through agent
            response = await self._message_handler(message)
            
            # Send response
            if response:
                await self.send_message(from_user, response)
            
            # Cleanup temp file
            try:
                os.remove(media_path)
            except:
                pass
                
        except Exception as e:
            print(f"[WeChat] Error handling media: {e}")
            import traceback
            traceback.print_exc()
    
    async def send_message(self, chat_id: str, content: str) -> bool:
        """Send message to WeChat."""
        try:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None,
                self._itchat.send,
                content,
                chat_id
            )
            return True
        except Exception as e:
            print(f"[WeChat] Failed to send message: {e}")
            return False
    
    async def stop(self) -> None:
        """Logout and cleanup."""
        self._running = False
        if self._itchat:
            try:
                loop = asyncio.get_event_loop()
                await loop.run_in_executor(None, self._itchat.logout)
            except:
                pass
