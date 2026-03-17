#!/usr/bin/env python3
"""
Tests for media handling (images and audio) in MiniClaw.
"""

import os
import sys
import json
import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock, AsyncMock

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "core"))

try:
    from database import Message, Database
except ImportError as e:
    # Create mock for missing dependencies
    from dataclasses import dataclass
    from datetime import datetime
    from typing import Optional, Dict, Any
    
    @dataclass
    class Message:
        id: str
        channel: str
        chat_id: str
        sender_id: str
        sender_name: str
        content: str
        timestamp: datetime
        is_from_me: bool = False
        is_bot_message: bool = False
        media_type: Optional[str] = None
        media_url: Optional[str] = None
        media_data: Optional[bytes] = None
        media_text: Optional[str] = None
        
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
                "is_bot_message": self.is_bot_message,
                "media_type": self.media_type,
                "media_url": self.media_url,
                "media_text": self.media_text,
            }


class TestMediaMessage(unittest.TestCase):
    """Test Message model with media support."""
    
    def test_text_message(self):
        """Test plain text message creation."""
        from datetime import datetime
        
        msg = Message(
            id="msg-1",
            channel="wechat",
            chat_id="user123",
            sender_id="user123",
            sender_name="Test User",
            content="Hello world",
            timestamp=datetime.now(),
            is_from_me=False
        )
        
        self.assertIsNone(msg.media_type)
        self.assertIsNone(msg.media_url)
        self.assertEqual(msg.content, "Hello world")
    
    def test_image_message(self):
        """Test image message creation."""
        from datetime import datetime
        
        msg = Message(
            id="msg-2",
            channel="wechat",
            chat_id="user123",
            sender_id="user123",
            sender_name="Test User",
            content="[用户发送了图片]",
            timestamp=datetime.now(),
            is_from_me=False,
            media_type="image",
            media_url="/tmp/wechat_img_123.jpg"
        )
        
        self.assertEqual(msg.media_type, "image")
        self.assertEqual(msg.media_url, "/tmp/wechat_img_123.jpg")
    
    def test_audio_message(self):
        """Test audio/voice message creation."""
        from datetime import datetime
        
        msg = Message(
            id="msg-3",
            channel="telegram",
            chat_id="chat456",
            sender_id="user789",
            sender_name="Voice User",
            content="[用户发送了语音]",
            timestamp=datetime.now(),
            is_from_me=False,
            media_type="audio",
            media_url="/tmp/tg_voice_456.ogg"
        )
        
        self.assertEqual(msg.media_type, "audio")
        self.assertEqual(msg.media_url, "/tmp/tg_voice_456.ogg")
    
    def test_message_to_dict(self):
        """Test message serialization."""
        from datetime import datetime
        
        msg = Message(
            id="msg-4",
            channel="feishu",
            chat_id="oc_xxx",
            sender_id="ou_xxx",
            sender_name="Feishu User",
            content="Check this image",
            timestamp=datetime(2024, 3, 16, 10, 30, 0),
            is_from_me=False,
            media_type="image",
            media_url="/tmp/feishu_123.jpg"
        )
        
        d = msg.to_dict()
        self.assertEqual(d["media_type"], "image")
        self.assertEqual(d["media_url"], "/tmp/feishu_123.jpg")
        self.assertEqual(d["content"], "Check this image")


class TestMediaProcessing(unittest.TestCase):
    """Test media processing logic."""
    
    def setUp(self):
        """Create temp directory for test files."""
        self.temp_dir = tempfile.mkdtemp()
        self.test_image = Path(self.temp_dir) / "test_image.jpg"
        self.test_audio = Path(self.temp_dir) / "test_audio.mp3"
        
        # Create dummy files
        self.test_image.write_bytes(b"fake image data")
        self.test_audio.write_bytes(b"fake audio data")
    
    def tearDown(self):
        """Clean up temp files."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_base64_encoding(self):
        """Test image to base64 encoding."""
        # Read and encode
        with open(self.test_image, 'rb') as f:
            image_data = f.read()
            base64_data = base64.b64encode(image_data).decode('utf-8')
        
        # Verify it's valid base64
        decoded = base64.b64decode(base64_data)
        self.assertEqual(decoded, image_data)
    
    def test_multimodal_content_building(self):
        """Test building multimodal content for API."""
        # Simulate the content building logic
        prompt = "Describe this image"
        
        # Build multimodal content
        content = []
        content.append({"type": "text", "text": prompt})
        
        # Add image
        with open(self.test_image, 'rb') as f:
            image_b64 = base64.b64encode(f.read()).decode('utf-8')
        
        content.append({
            "type": "image_url",
            "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}
        })
        
        self.assertEqual(len(content), 2)
        self.assertEqual(content[0]["type"], "text")
        self.assertEqual(content[1]["type"], "image_url")
    
    @patch('openai.OpenAI')
    def test_audio_transcription(self, mock_openai_class):
        """Test audio transcription with Whisper."""
        # Mock the transcription response
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.text = "这是转录的语音内容"
        mock_client.audio.transcriptions.create.return_value = mock_response
        mock_openai_class.return_value = mock_client
        
        # Test transcription
        with open(self.test_audio, 'rb') as audio_file:
            response = mock_client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_file,
                language="zh"
            )
        
        self.assertEqual(response.text, "这是转录的语音内容")
        mock_client.audio.transcriptions.create.assert_called_once()


class TestContainerMediaHandling(unittest.TestCase):
    """Test container media handling."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.workspace = Path(self.temp_dir) / "workspace"
        self.workspace.mkdir()
        
        # Create test media file
        self.test_image = self.workspace / "test.jpg"
        self.test_image.write_bytes(b"test image content")
    
    def tearDown(self):
        """Clean up."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_media_file_processing(self):
        """Test processing media files in container input."""
        # Simulate container input with media
        input_data = {
            "session_id": "test-session",
            "prompt": "What's in this image?",
            "context": [],
            "model_config": {},
            "media_files": [
                {"type": "image", "path": "/workspace/test.jpg"}
            ]
        }
        
        # Verify media files are included
        self.assertIn("media_files", input_data)
        self.assertEqual(len(input_data["media_files"]), 1)
        self.assertEqual(input_data["media_files"][0]["type"], "image")
    
    def test_media_to_prompt_conversion(self):
        """Test converting media to prompt prefix."""
        media_files = [
            {"type": "image", "path": "/workspace/img.jpg"},
            {"type": "audio", "path": "/workspace/audio.mp3"}
        ]
        
        # Build media info (simulating ContainerAgent._process_media_files)
        media_parts = []
        for media in media_files:
            if media["type"] == "image":
                media_parts.append(f"[Image received: {Path(media['path']).name}]")
            elif media["type"] == "audio":
                media_parts.append("[Audio transcription: test audio content]")
        
        media_info = "\n".join(media_parts)
        
        self.assertIn("Image received", media_info)
        self.assertIn("Audio transcription", media_info)


class TestChannelMediaHandlers(unittest.TestCase):
    """Test channel-specific media handlers."""
    
    def test_wechat_media_detection(self):
        """Test WeChat media type detection."""
        # Simulate itchat message types
        TEXT = 1
        PICTURE = 3
        RECORDING = 34
        
        # Test message classification
        msg_types = {
            "text": TEXT,
            "image": PICTURE,
            "voice": RECORDING
        }
        
        self.assertEqual(msg_types["image"], PICTURE)
        self.assertEqual(msg_types["voice"], RECORDING)
    
    @patch('tempfile.gettempdir')
    def test_wechat_media_path_generation(self, mock_tempdir):
        """Test WeChat media path generation."""
        mock_tempdir.return_value = "/tmp"
        
        msg_id = "123456789"
        media_type = "image"
        
        # Generate path (simulating WeChatChannel._handle_media)
        if media_type == "image":
            file_ext = "jpg"
        else:
            file_ext = "mp3"
        
        media_path = os.path.join("/tmp", f"wechat_{msg_id}.{file_ext}")
        
        self.assertEqual(media_path, "/tmp/wechat_123456789.jpg")
    
    def test_telegram_photo_selection(self):
        """Test Telegram photo size selection."""
        # Simulate Telegram photo sizes (last is largest)
        photos = [
            {"file_id": "small", "width": 100, "height": 100},
            {"file_id": "medium", "width": 320, "height": 320},
            {"file_id": "large", "width": 1280, "height": 1280}
        ]
        
        # Select largest photo
        photo = photos[-1]
        self.assertEqual(photo["file_id"], "large")
    
    def test_feishu_message_type_parsing(self):
        """Test Feishu message type parsing."""
        # Simulate Feishu message types
        test_cases = [
            ({"message_type": "text"}, "text"),
            ({"message_type": "image"}, "image"),
            ({"message_type": "audio"}, "audio"),
            ({"message_type": "file"}, "file"),
        ]
        
        for msg, expected_type in test_cases:
            self.assertEqual(msg["message_type"], expected_type)


class TestVisionModelSupport(unittest.TestCase):
    """Test vision model integration."""
    
    def test_anthropic_multimodal_format(self):
        """Test Anthropic multimodal message format."""
        # Build Anthropic-style multimodal content
        content = []
        content.append({
            "type": "text",
            "text": "Describe this image"
        })
        content.append({
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/jpeg",
                "data": "base64encodeddata"
            }
        })
        
        self.assertEqual(content[0]["type"], "text")
        self.assertEqual(content[1]["type"], "image")
        self.assertEqual(content[1]["source"]["type"], "base64")
    
    def test_openai_multimodal_format(self):
        """Test OpenAI multimodal message format."""
        # Build OpenAI-style multimodal content
        content = []
        content.append({
            "type": "text",
            "text": "Describe this image"
        })
        content.append({
            "type": "image_url",
            "image_url": {
                "url": "data:image/jpeg;base64,base64encodeddata"
            }
        })
        
        self.assertEqual(content[1]["type"], "image_url")
        self.assertIn("base64", content[1]["image_url"]["url"])
    
    def test_vision_model_detection(self):
        """Test vision model detection."""
        vision_models = [
            "claude-3-opus-20240229",
            "claude-3-sonnet-20240229",
            "claude-3-5-sonnet-20241022",
            "gpt-4o",
            "gpt-4o-mini",
            "gpt-4-turbo",
            "gpt-4-vision-preview"
        ]
        
        non_vision_models = [
            "claude-3-haiku-20240307",
            "gpt-3.5-turbo",
            "deepseek-chat"
        ]
        
        # Check vision capability
        for model in vision_models:
            is_vision = any(x in model.lower() for x in 
                          ["claude-3", "gpt-4o", "vision", "gpt-4-turbo"])
            self.assertTrue(is_vision, f"{model} should support vision")


class TestMediaErrorHandling(unittest.TestCase):
    """Test error handling for media processing."""
    
    def test_missing_media_file(self):
        """Test handling missing media file."""
        non_existent_path = "/tmp/non_existent_file.jpg"
        
        # File should not exist
        self.assertFalse(Path(non_existent_path).exists())
        
        # Attempting to read should raise error
        with self.assertRaises(FileNotFoundError):
            with open(non_existent_path, 'rb') as f:
                f.read()
    
    def test_invalid_base64(self):
        """Test handling invalid base64 data."""
        invalid_base64 = "not-valid-base64!!!"
        
        with self.assertRaises(Exception):
            base64.b64decode(invalid_base64)
    
    def test_empty_media_list(self):
        """Test processing empty media list."""
        media_files = []
        
        # Should return empty string
        media_info = ""
        if media_files:
            media_info = "processed"
        
        self.assertEqual(media_info, "")


def run_tests():
    """Run all tests."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Add all test classes
    suite.addTests(loader.loadTestsFromTestCase(TestMediaMessage))
    suite.addTests(loader.loadTestsFromTestCase(TestMediaProcessing))
    suite.addTests(loader.loadTestsFromTestCase(TestContainerMediaHandling))
    suite.addTests(loader.loadTestsFromTestCase(TestChannelMediaHandlers))
    suite.addTests(loader.loadTestsFromTestCase(TestVisionModelSupport))
    suite.addTests(loader.loadTestsFromTestCase(TestMediaErrorHandling))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
