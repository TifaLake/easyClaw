"""
Base channel interface.
"""

from abc import ABC, abstractmethod
from typing import Callable, Dict, Any, Optional


class BaseChannel(ABC):
    """Abstract base class for chat channels."""
    
    name: str = ""
    supports_image: bool = False
    supports_audio: bool = False
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self._running = False
        self._message_handler: Callable = None
    
    @abstractmethod
    async def start(self, on_message: Callable[[Dict[str, Any]], Any]) -> None:
        """
        Start the channel and begin listening for messages.
        
        Args:
            on_message: Callback function(message) -> response_string
        """
        pass
    
    @abstractmethod
    async def stop(self) -> None:
        """Stop the channel and cleanup resources."""
        pass
    
    @abstractmethod
    async def send_message(self, chat_id: str, content: str) -> bool:
        """
        Send a message to a chat.
        
        Args:
            chat_id: Target chat/room ID
            content: Message content
        
        Returns:
            True if sent successfully
        """
        pass
    
    async def send_image(self, chat_id: str, image_path: str, caption: str = "") -> bool:
        """
        Send an image to a chat.
        
        Args:
            chat_id: Target chat/room ID
            image_path: Path to image file
            caption: Optional caption
        
        Returns:
            True if sent successfully
        """
        # Default: not supported, send as text
        return await self.send_message(chat_id, f"[Image: {caption}]")
    
    @property
    def is_running(self) -> bool:
        """Check if channel is running."""
        return self._running
    
    def is_user_allowed(self, user_id: str) -> bool:
        """Check if user is in allowlist (if configured)."""
        allowed = self.config.get("allowed_users", [])
        if not allowed:
            return True  # Allow all if no list
        return user_id in allowed
    
    def is_group_allowed(self, group_name: str) -> bool:
        """Check if group is in allowlist (if configured)."""
        allowed = self.config.get("allowed_groups", [])
        if not allowed:
            return True  # Allow all if no list
        return group_name in allowed
    
    async def download_media(self, url: str, dest_path: str) -> bool:
        """Download media from URL to local path."""
        try:
            import urllib.request
            import ssl
            
            # Create SSL context that doesn't verify certificates
            ssl_context = ssl.create_default_context()
            ssl_context.check_hostname = False
            ssl_context.verify_mode = ssl.CERT_NONE
            
            req = urllib.request.Request(
                url,
                headers={'User-Agent': 'Mozilla/5.0'}
            )
            
            with urllib.request.urlopen(req, context=ssl_context, timeout=30) as resp:
                data = resp.read()
                with open(dest_path, 'wb') as f:
                    f.write(data)
                return True
        except Exception as e:
            print(f"[Channel] Failed to download media: {e}")
            return False
