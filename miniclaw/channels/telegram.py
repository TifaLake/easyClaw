"""
Telegram channel using python-telegram-bot.
Supports private chats, groups, and mentions.
"""

import asyncio
from typing import Dict, Any
from datetime import datetime

from .base import BaseChannel

# Lazy import
telegram = None
Application = None
ContextTypes = None


def _import_telegram():
    """Lazy import telegram."""
    global telegram, Application, ContextTypes
    try:
        from telegram import Update
        from telegram.ext import Application, ContextTypes
        return Update, Application, ContextTypes
    except ImportError:
        raise ImportError(
            "Telegram channel requires 'python-telegram-bot'. "
            "Install with: pip install python-telegram-bot"
        )


class TelegramChannel(BaseChannel):
    """Telegram channel implementation."""
    
    name = "telegram"
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.token = config.get("token", "")
        self.allowed_chats = config.get("allowed_chats", [])  # Chat IDs
        self.allowed_users = config.get("allowed_users", [])  # User IDs
        self.bot_username = config.get("bot_username", "")
        
        self._app = None
        self._running = False
    
    async def start(self, on_message) -> None:
        """Start Telegram bot."""
        if not self.token:
            raise ValueError("Telegram token is required")
        
        Update, Application, ContextTypes = _import_telegram()
        self._message_handler = on_message
        
        # Build application
        self._app = Application.builder().token(self.token).build()
        
        # Get bot info
        await self._app.initialize()
        bot_info = await self._app.bot.get_me()
        self.bot_username = bot_info.username
        print(f"[Telegram] Bot started: @{self.bot_username}")
        
        # Register handlers
        from telegram.ext import MessageHandler, filters
        
        # Handle text messages
        self._app.add_handler(
            MessageHandler(filters.TEXT & ~filters.COMMAND, self._handle_message)
        )
        
        # Handle photo messages
        self._app.add_handler(
            MessageHandler(filters.PHOTO, self._handle_photo)
        )
        
        # Handle voice messages
        self._app.add_handler(
            MessageHandler(filters.VOICE, self._handle_voice)
        )
        
        self._running = True
        
        # Start polling
        await self._app.start()
        await self._app.updater.start_polling(drop_pending_updates=True)
        
        # Keep running
        while self._running:
            await asyncio.sleep(1)
    
    async def _handle_message(self, update, context):
        """Handle incoming message."""
        try:
            message = update.effective_message
            user = update.effective_user
            chat = update.effective_chat
            
            if not message or not user or not chat:
                return
            
            # Check allowlists
            if self.allowed_users and str(user.id) not in self.allowed_users:
                return
            if self.allowed_chats and str(chat.id) not in self.allowed_chats:
                return
            
            # Check for mention in groups
            text = message.text or ""
            is_mentioned = False
            
            if chat.type in ["group", "supergroup"]:
                # Check if bot is mentioned
                if f"@{self.bot_username}" in text:
                    is_mentioned = True
                    text = text.replace(f"@{self.bot_username}", "").strip()
                elif message.reply_to_message and message.reply_to_message.from_user.username == self.bot_username:
                    is_mentioned = True
                
                if not is_mentioned and not text.startswith("/"):
                    return  # Not mentioned, ignore
            
            # Create message
            msg_obj = {
                "id": str(message.message_id),
                "channel": "telegram",
                "chat_id": str(chat.id),
                "sender_id": str(user.id),
                "sender_name": user.username or user.first_name or str(user.id),
                "content": text,
                "timestamp": datetime.now(),
                "is_from_me": False,
            }
            
            print(f"[Telegram] {msg_obj['sender_name']}: {text[:50]}...")
            
            # Process
            response = await self._message_handler(msg_obj)
            
            # Reply
            if response:
                await message.reply_text(response[:4000])  # Telegram limit
                
        except Exception as e:
            print(f"[Telegram] Error: {e}")
    
    async def _handle_photo(self, update, context):
        """Handle photo messages."""
        try:
            message = update.effective_message
            user = update.effective_user
            chat = update.effective_chat
            
            if not message or not user or not chat:
                return
            
            # Check allowlists
            if self.allowed_users and str(user.id) not in self.allowed_users:
                return
            if self.allowed_chats and str(chat.id) not in self.allowed_chats:
                return
            
            # Get the largest photo
            photo = message.photo[-1] if message.photo else None
            if not photo:
                return
            
            # Download photo
            print(f"[Telegram] Downloading photo from {user.username or user.first_name}...")
            file = await photo.get_file()
            
            import tempfile
            import os
            temp_dir = tempfile.gettempdir()
            photo_path = os.path.join(temp_dir, f"tg_{message.message_id}.jpg")
            await file.download_to_drive(photo_path)
            
            # Get caption if any
            caption = message.caption or "[用户发送了图片]"
            
            # Create message
            msg_obj = {
                "id": str(message.message_id),
                "channel": "telegram",
                "chat_id": str(chat.id),
                "sender_id": str(user.id),
                "sender_name": user.username or user.first_name or str(user.id),
                "content": caption,
                "timestamp": datetime.now(),
                "is_from_me": False,
                "media_type": "image",
                "media_url": photo_path,
            }
            
            print(f"[Telegram] Photo from {msg_obj['sender_name']}: {caption[:50]}...")
            
            # Process
            response = await self._message_handler(msg_obj)
            
            # Reply
            if response:
                await message.reply_text(response[:4000])
            
            # Cleanup
            try:
                os.remove(photo_path)
            except:
                pass
                
        except Exception as e:
            print(f"[Telegram] Photo error: {e}")
    
    async def _handle_voice(self, update, context):
        """Handle voice messages."""
        try:
            message = update.effective_message
            user = update.effective_user
            chat = update.effective_chat
            
            if not message or not user or not chat:
                return
            
            # Check allowlists
            if self.allowed_users and str(user.id) not in self.allowed_users:
                return
            if self.allowed_chats and str(chat.id) not in self.allowed_chats:
                return
            
            # Download voice
            print(f"[Telegram] Downloading voice from {user.username or user.first_name}...")
            voice = message.voice
            file = await voice.get_file()
            
            import tempfile
            import os
            temp_dir = tempfile.gettempdir()
            voice_path = os.path.join(temp_dir, f"tg_{message.message_id}.ogg")
            await file.download_to_drive(voice_path)
            
            # Create message
            msg_obj = {
                "id": str(message.message_id),
                "channel": "telegram",
                "chat_id": str(chat.id),
                "sender_id": str(user.id),
                "sender_name": user.username or user.first_name or str(user.id),
                "content": "[用户发送了语音]",
                "timestamp": datetime.now(),
                "is_from_me": False,
                "media_type": "audio",
                "media_url": voice_path,
            }
            
            print(f"[Telegram] Voice from {msg_obj['sender_name']}")
            
            # Process
            response = await self._message_handler(msg_obj)
            
            # Reply
            if response:
                await message.reply_text(response[:4000])
            
            # Cleanup
            try:
                os.remove(voice_path)
            except:
                pass
                
        except Exception as e:
            print(f"[Telegram] Voice error: {e}")
    
    async def send_message(self, chat_id: str, content: str) -> bool:
        """Send message."""
        try:
            await self._app.bot.send_message(
                chat_id=chat_id,
                text=content[:4000]
            )
            return True
        except Exception as e:
            print(f"[Telegram] Send error: {e}")
            return False
    
    async def stop(self) -> None:
        """Stop bot."""
        self._running = False
        if self._app:
            await self._app.updater.stop()
            await self._app.stop()
            await self._app.shutdown()
