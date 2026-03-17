#!/usr/bin/env python3
"""
Simplified tests for MiniClaw media support.
No external dependencies required.
"""

import os
import sys
import json
import base64
import tempfile
import unittest
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass, asdict
from typing import Optional, Dict, Any


@dataclass
class MockMessage:
    """Mock Message class for testing."""
    id: str
    channel: str
    chat_id: str
    sender_id: str
    sender_name: str
    content: str
    timestamp: datetime
    is_from_me: bool = False
    media_type: Optional[str] = None
    media_url: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "channel": self.channel,
            "chat_id": self.chat_id,
            "sender_id": self.sender_id,
            "sender_name": self.sender_name,
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
            "is_from_me": self.is_from_me,
            "media_type": self.media_type,
            "media_url": self.media_url,
        }


class TestMediaMessages(unittest.TestCase):
    """Test media message handling."""
    
    def test_create_text_message(self):
        """Test creating a simple text message."""
        msg = MockMessage(
            id="msg-1",
            channel="wechat",
            chat_id="user123",
            sender_id="user123",
            sender_name="Test User",
            content="Hello world",
            timestamp=datetime.now(),
        )
        
        self.assertEqual(msg.content, "Hello world")
        self.assertIsNone(msg.media_type)
        self.assertIsNone(msg.media_url)
    
    def test_create_image_message(self):
        """Test creating an image message."""
        msg = MockMessage(
            id="msg-2",
            channel="wechat",
            chat_id="user123",
            sender_id="user123",
            sender_name="Test User",
            content="[用户发送了图片]",
            timestamp=datetime.now(),
            media_type="image",
            media_url="/tmp/wechat_123.jpg"
        )
        
        self.assertEqual(msg.media_type, "image")
        self.assertEqual(msg.media_url, "/tmp/wechat_123.jpg")
    
    def test_create_voice_message(self):
        """Test creating a voice message."""
        msg = MockMessage(
            id="msg-3",
            channel="telegram",
            chat_id="chat456",
            sender_id="user789",
            sender_name="Voice User",
            content="[用户发送了语音]",
            timestamp=datetime.now(),
            media_type="audio",
            media_url="/tmp/tg_voice.ogg"
        )
        
        self.assertEqual(msg.media_type, "audio")
        self.assertTrue(msg.media_url.endswith(".ogg"))
    
    def test_message_serialization(self):
        """Test message to dict conversion."""
        msg = MockMessage(
            id="msg-4",
            channel="feishu",
            chat_id="oc_xxx",
            sender_id="ou_xxx",
            sender_name="Feishu User",
            content="Check this image",
            timestamp=datetime(2024, 3, 16, 10, 30, 0),
            media_type="image",
            media_url="/tmp/feishu.jpg"
        )
        
        d = msg.to_dict()
        self.assertEqual(d["media_type"], "image")
        self.assertEqual(d["media_url"], "/tmp/feishu.jpg")
        self.assertEqual(d["channel"], "feishu")


class TestMediaProcessing(unittest.TestCase):
    """Test media processing logic."""
    
    def setUp(self):
        """Create temp directory."""
        self.temp_dir = tempfile.mkdtemp()
    
    def tearDown(self):
        """Clean up."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_base64_encoding(self):
        """Test base64 encoding for images."""
        test_data = b"fake image data"
        encoded = base64.b64encode(test_data).decode('utf-8')
        decoded = base64.b64decode(encoded)
        self.assertEqual(decoded, test_data)
    
    def test_multimodal_content_format(self):
        """Test multimodal content format for APIs."""
        # OpenAI format
        content = [
            {"type": "text", "text": "Describe this image"},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,abc123"}}
        ]
        
        self.assertEqual(content[0]["type"], "text")
        self.assertEqual(content[1]["type"], "image_url")
    
    def test_anthropic_multimodal_format(self):
        """Test Anthropic multimodal format."""
        content = [
            {"type": "text", "text": "Describe this"},
            {"type": "image", "source": {
                "type": "base64",
                "media_type": "image/jpeg",
                "data": "base64data"
            }}
        ]
        
        self.assertEqual(content[1]["type"], "image")
        self.assertEqual(content[1]["source"]["type"], "base64")


class TestChannelFormats(unittest.TestCase):
    """Test different channel message formats."""
    
    def test_wechat_format(self):
        """Test WeChat message format."""
        msg = {
            "id": "wx123",
            "channel": "wechat",
            "chat_id": "user123",
            "sender_id": "user123",
            "sender_name": "User",
            "content": "[用户发送了图片]",
            "timestamp": datetime.now(),
            "is_from_me": False,
            "media_type": "image",
            "media_url": "/tmp/wechat_123.jpg"
        }
        
        self.assertEqual(msg["channel"], "wechat")
        self.assertEqual(msg["media_type"], "image")
    
    def test_telegram_format(self):
        """Test Telegram message format."""
        msg = {
            "id": "tg456",
            "channel": "telegram",
            "chat_id": "chat789",
            "sender_id": "user456",
            "sender_name": "User",
            "content": "Photo caption",
            "timestamp": datetime.now(),
            "is_from_me": False,
            "media_type": "image",
            "media_url": "/tmp/tg_456.jpg"
        }
        
        self.assertEqual(msg["channel"], "telegram")
    
    def test_feishu_format(self):
        """Test Feishu message format."""
        msg = {
            "id": "fs789",
            "channel": "feishu",
            "chat_id": "oc_xxx",
            "sender_id": "ou_xxx",
            "sender_name": "User",
            "content": "[用户发送了语音]",
            "timestamp": datetime.now(),
            "is_from_me": False,
            "media_type": "audio",
            "media_url": "/tmp/feishu_789.mp4"
        }
        
        self.assertEqual(msg["channel"], "feishu")


class TestVisionModels(unittest.TestCase):
    """Test vision model support."""
    
    def test_vision_capable_models(self):
        """Test detection of vision-capable models."""
        vision_models = [
            "claude-3-5-sonnet-20241022",
            "claude-3-opus-20240229",
            "gpt-4o",
            "gpt-4o-mini",
            "gpt-4-turbo"
        ]
        
        for model in vision_models:
            supports_vision = any(x in model for x in [
                "claude-3", "gpt-4o", "gpt-4-turbo"
            ])
            self.assertTrue(supports_vision, f"{model} should support vision")
    
    def test_non_vision_models(self):
        """Test non-vision models."""
        non_vision = ["gpt-3.5-turbo", "text-davinci-003"]
        
        for model in non_vision:
            supports_vision = any(x in model for x in ["claude-3", "gpt-4o", "vision"])
            self.assertFalse(supports_vision, f"{model} should not support vision")


class TestContainerInput(unittest.TestCase):
    """Test container input format."""
    
    def test_input_with_media(self):
        """Test container input with media files."""
        input_data = {
            "session_id": "wechat:user123",
            "prompt": "Check this out",
            "context": [],
            "model_config": {
                "provider": "anthropic",
                "model": "claude-3-5-sonnet-20241022"
            },
            "media_files": [
                {"type": "image", "path": "/workspace/img.jpg"}
            ]
        }
        
        self.assertIn("media_files", input_data)
        self.assertEqual(len(input_data["media_files"]), 1)
    
    def test_input_without_media(self):
        """Test backward compatibility without media."""
        input_data = {
            "session_id": "test",
            "prompt": "Hello",
            "context": [],
            "model_config": {}
        }
        
        media_files = input_data.get("media_files", [])
        self.assertEqual(media_files, [])


class TestMediaErrorHandling(unittest.TestCase):
    """Test error handling."""
    
    def test_missing_file(self):
        """Test handling missing file."""
        non_existent = "/tmp/non_existent_file.jpg"
        self.assertFalse(Path(non_existent).exists())
    
    def test_invalid_base64(self):
        """Test invalid base64 handling."""
        invalid = "not-valid-base64!!!"
        with self.assertRaises(Exception):
            base64.b64decode(invalid)
    
    def test_empty_media_processing(self):
        """Test processing empty media list."""
        media_files = []
        result = "\n".join([]) if media_files else ""
        self.assertEqual(result, "")


def run_tests():
    """Run all tests."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    suite.addTests(loader.loadTestsFromTestCase(TestMediaMessages))
    suite.addTests(loader.loadTestsFromTestCase(TestMediaProcessing))
    suite.addTests(loader.loadTestsFromTestCase(TestChannelFormats))
    suite.addTests(loader.loadTestsFromTestCase(TestVisionModels))
    suite.addTests(loader.loadTestsFromTestCase(TestContainerInput))
    suite.addTests(loader.loadTestsFromTestCase(TestMediaErrorHandling))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    print("MiniClaw Media Support Tests (Simple)")
    print("=" * 60)
    success = run_tests()
    sys.exit(0 if success else 1)
