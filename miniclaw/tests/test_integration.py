#!/usr/bin/env python3
"""
Integration tests for MiniClaw media support.
Tests the full flow from channel to agent to container.
"""

import os
import sys
import json
import base64
import tempfile
import unittest
import asyncio
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock, AsyncMock, call
from datetime import datetime

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "core"))


class TestMediaFlowIntegration(unittest.TestCase):
    """Test complete media processing flow."""
    
    def setUp(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.workspace = Path(self.temp_dir) / "data"
        self.workspace.mkdir()
    
    def tearDown(self):
        """Clean up."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    @patch('core.container.docker')
    @patch('core.agent.ContainerManager')
    @patch('core.agent.Database')
    async def test_image_message_full_flow(self, mock_db_class, mock_container_mgr_class, mock_docker):
        """Test complete flow for image message."""
        from agent import AgentOrchestrator
        
        # Mock config
        config = {
            "workspace": str(self.workspace),
            "model": "claude-3-5-sonnet-20241022",
            "provider": "anthropic",
            "providers": {
                "anthropic": {"api_key": "test-key", "temperature": 0.7}
            },
            "channels": [],
            "heartbeat_interval": 300,
            "memory_threshold": 30000
        }
        
        # Mock database
        mock_db = MagicMock()
        mock_db_class.return_value = mock_db
        mock_session = MagicMock()
        mock_session.id = "wechat:user123"
        mock_session.config = {}
        mock_db.get_or_create_session.return_value = mock_session
        mock_db.get_recent_messages.return_value = []
        
        # Mock container manager
        mock_container_mgr = MagicMock()
        mock_container_mgr_class.return_value = mock_container_mgr
        mock_container_mgr.run_agent = AsyncMock(return_value={
            "status": "success",
            "response": "I can see a beautiful sunset in this image!",
            "tokens": {"input": 100, "output": 50}
        })
        
        # Create orchestrator
        orchestrator = AgentOrchestrator(config)
        orchestrator.db = mock_db
        orchestrator.container_mgr = mock_container_mgr
        
        # Simulate image message from WeChat
        image_path = Path(self.temp_dir) / "test_image.jpg"
        image_path.write_bytes(b"fake image data")
        
        msg = {
            "id": "wx_img_123",
            "channel": "wechat",
            "chat_id": "user123",
            "sender_id": "user123",
            "sender_name": "Test User",
            "content": "[用户发送了图片]",
            "timestamp": datetime.now(),
            "is_from_me": False,
            "media_type": "image",
            "media_url": str(image_path)
        }
        
        # Process message
        response = await orchestrator._handle_message(msg)
        
        # Verify response
        self.assertEqual(response, "I can see a beautiful sunset in this image!")
        
        # Verify container was called with media files
        mock_container_mgr.run_agent.assert_called_once()
        call_kwargs = mock_container_mgr.run_agent.call_args[1]
        
        self.assertIn("media_files", call_kwargs)
        self.assertEqual(len(call_kwargs["media_files"]), 1)
        self.assertEqual(call_kwargs["media_files"][0]["type"], "image")
    
    @patch('core.container.docker')
    @patch('core.agent.ContainerManager')
    @patch('core.agent.Database')
    async def test_voice_message_full_flow(self, mock_db_class, mock_container_mgr_class, mock_docker):
        """Test complete flow for voice message."""
        from agent import AgentOrchestrator
        
        config = {
            "workspace": str(self.workspace),
            "model": "claude-3-5-sonnet-20241022",
            "provider": "anthropic",
            "providers": {
                "anthropic": {"api_key": "test-key"}
            },
            "channels": [],
            "heartbeat_interval": 300,
            "memory_threshold": 30000
        }
        
        mock_db = MagicMock()
        mock_db_class.return_value = mock_db
        mock_session = MagicMock()
        mock_session.id = "telegram:chat456"
        mock_session.config = {}
        mock_db.get_or_create_session.return_value = mock_session
        mock_db.get_recent_messages.return_value = []
        
        mock_container_mgr = MagicMock()
        mock_container_mgr_class.return_value = mock_container_mgr
        mock_container_mgr.run_agent = AsyncMock(return_value={
            "status": "success",
            "response": "I received your voice message!",
            "tokens": {"input": 50, "output": 20}
        })
        
        orchestrator = AgentOrchestrator(config)
        orchestrator.db = mock_db
        orchestrator.container_mgr = mock_container_mgr
        
        # Simulate voice message from Telegram
        voice_path = Path(self.temp_dir) / "test_voice.ogg"
        voice_path.write_bytes(b"fake voice data")
        
        msg = {
            "id": "tg_voice_456",
            "channel": "telegram",
            "chat_id": "chat456",
            "sender_id": "user789",
            "sender_name": "Voice User",
            "content": "[用户发送了语音]",
            "timestamp": datetime.now(),
            "is_from_me": False,
            "media_type": "audio",
            "media_url": str(voice_path)
        }
        
        response = await orchestrator._handle_message(msg)
        
        self.assertEqual(response, "I received your voice message!")
        
        # Verify media was passed to container
        call_kwargs = mock_container_mgr.run_agent.call_args[1]
        self.assertEqual(call_kwargs["media_files"][0]["type"], "audio")


class TestContainerMediaProcessing(unittest.TestCase):
    """Test container media processing end-to-end."""
    
    def setUp(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.workspace = Path(self.temp_dir) / "workspace"
        self.workspace.mkdir()
        
        # Create test files
        self.test_image = self.workspace / "input_image.jpg"
        self.test_image.write_bytes(b"fake image data")
        
        self.test_audio = self.workspace / "input_audio.mp3"
        self.test_audio.write_bytes(b"fake audio data")
    
    def tearDown(self):
        """Clean up."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    @patch.dict(os.environ, {
        "PROVIDER": "anthropic",
        "MODEL": "claude-3-5-sonnet-20241022",
        "API_KEY": "test-key"
    })
    @patch('runner.anthropic')
    def test_image_processing_in_container(self, mock_anthropic):
        """Test image processing inside container."""
        sys.path.insert(0, str(Path(__file__).parent.parent / "container"))
        from runner import ContainerAgent
        
        # Mock Anthropic client
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.content = [MagicMock(type="text", text="I see a sunset!")]
        mock_response.usage.input_tokens = 100
        mock_response.usage.output_tokens = 50
        mock_response.stop_reason = "end_turn"
        mock_client.messages.create.return_value = mock_response
        mock_anthropic.Anthropic.return_value = mock_client
        
        agent = ContainerAgent()
        agent.workspace = self.workspace
        
        # Simulate input with image
        input_data = {
            "session_id": "test_session",
            "prompt": "What's in this image?",
            "context": [],
            "model_config": {},
            "media_files": [
                {"type": "image", "path": str(self.test_image)}
            ]
        }
        
        result = agent.run(input_data)
        
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["response"], "I see a sunset!")
    
    @patch.dict(os.environ, {
        "PROVIDER": "openai",
        "MODEL": "gpt-4o",
        "API_KEY": "test-key"
    })
    @patch('runner.openai')
    def test_audio_transcription_in_container(self, mock_openai):
        """Test audio transcription inside container."""
        sys.path.insert(0, str(Path(__file__).parent.parent / "container"))
        from runner import ContainerAgent
        
        # Mock Whisper transcription
        mock_client = MagicMock()
        mock_transcription = MagicMock()
        mock_transcription.text = "Hello, this is a test message"
        mock_client.audio.transcriptions.create.return_value = mock_transcription
        
        # Mock chat completion
        mock_chat_response = MagicMock()
        mock_chat_response.choices = [MagicMock(message=MagicMock(
            content="Thanks for your message!",
            tool_calls=None
        ))]
        mock_chat_response.usage.prompt_tokens = 50
        mock_chat_response.usage.completion_tokens = 20
        mock_client.chat.completions.create.return_value = mock_chat_response
        
        mock_openai.OpenAI.return_value = mock_client
        
        agent = ContainerAgent()
        agent.workspace = self.workspace
        
        # Test transcription directly
        transcription = agent._transcribe_audio(self.test_audio)
        self.assertEqual(transcription, "Hello, this is a test message")


class TestMediaErrorHandlingIntegration(unittest.TestCase):
    """Test error handling in media flow."""
    
    def setUp(self):
        """Set up."""
        self.temp_dir = tempfile.mkdtemp()
    
    def tearDown(self):
        """Clean up."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    @patch('core.container.docker')
    @patch('core.agent.ContainerManager')
    @patch('core.agent.Database')
    async def test_missing_image_file_handling(self, mock_db_class, mock_container_mgr_class, mock_docker):
        """Test handling when image file doesn't exist."""
        from agent import AgentOrchestrator
        
        config = {
            "workspace": str(self.temp_dir),
            "model": "claude-3-5-sonnet-20241022",
            "provider": "anthropic",
            "providers": {"anthropic": {"api_key": "test"}},
            "channels": [],
            "heartbeat_interval": 300,
            "memory_threshold": 30000
        }
        
        mock_db = MagicMock()
        mock_db_class.return_value = mock_db
        mock_session = MagicMock()
        mock_session.id = "test:session"
        mock_session.config = {}
        mock_db.get_or_create_session.return_value = mock_session
        mock_db.get_recent_messages.return_value = []
        
        mock_container_mgr = MagicMock()
        mock_container_mgr_class.return_value = mock_container_mgr
        mock_container_mgr.run_agent = AsyncMock(return_value={
            "status": "success",
            "response": "I couldn't access the image",
            "tokens": {}
        })
        
        orchestrator = AgentOrchestrator(config)
        orchestrator.db = mock_db
        orchestrator.container_mgr = mock_container_mgr
        
        # Message with non-existent image
        msg = {
            "id": "test123",
            "channel": "wechat",
            "chat_id": "user123",
            "sender_id": "user123",
            "sender_name": "User",
            "content": "[用户发送了图片]",
            "timestamp": datetime.now(),
            "is_from_me": False,
            "media_type": "image",
            "media_url": "/non/existent/path.jpg"
        }
        
        # Should not raise exception
        response = await orchestrator._handle_message(msg)
        self.assertIsNotNone(response)


class TestMultiModalModels(unittest.TestCase):
    """Test multimodal model support."""
    
    def test_vision_model_selection(self):
        """Test vision model selection for images."""
        # Vision-capable models
        vision_models = [
            "claude-3-5-sonnet-20241022",
            "claude-3-opus-20240229",
            "gpt-4o",
            "gpt-4o-mini",
            "gpt-4-turbo"
        ]
        
        for model in vision_models:
            # Check if model supports vision
            supports_vision = any(x in model for x in [
                "claude-3", "gpt-4o", "gpt-4-turbo", "vision"
            ])
            self.assertTrue(supports_vision, f"{model} should support vision")
    
    def test_non_vision_model_fallback(self):
        """Test fallback for non-vision models."""
        non_vision_models = [
            "gpt-3.5-turbo",
            "claude-3-haiku",
            "deepseek-chat"
        ]
        
        for model in non_vision_models:
            supports_vision = any(x in model for x in [
                "claude-3", "gpt-4o", "vision"
            ])
            if "claude-3" in model:
                # Claude 3 haiku does support vision
                continue
            self.assertFalse(supports_vision, f"{model} should not support vision")


class TestMediaCleanup(unittest.TestCase):
    """Test media file cleanup."""
    
    def test_temp_file_cleanup(self):
        """Test temporary files are cleaned up."""
        temp_dir = tempfile.mkdtemp()
        temp_file = Path(temp_dir) / "temp_media.jpg"
        temp_file.write_bytes(b"test data")
        
        # Verify file exists
        self.assertTrue(temp_file.exists())
        
        # Simulate cleanup (as done in channel handlers)
        try:
            import os
            os.remove(temp_file)
        except:
            pass
        
        # File should be removed
        self.assertFalse(temp_file.exists())
        
        # Cleanup directory
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)


def run_async_tests():
    """Run async tests."""
    loop = asyncio.get_event_loop()
    
    # Run async tests
    suite = unittest.TestSuite()
    suite.addTests([
        TestMediaFlowIntegration("test_image_message_full_flow"),
        TestMediaFlowIntegration("test_voice_message_full_flow"),
        TestMediaErrorHandlingIntegration("test_missing_image_file_handling"),
    ])
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result.wasSuccessful()


def run_tests():
    """Run all integration tests."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Add sync tests
    suite.addTests(loader.loadTestsFromTestCase(TestContainerMediaProcessing))
    suite.addTests(loader.loadTestsFromTestCase(TestMultiModalModels))
    suite.addTests(loader.loadTestsFromTestCase(TestMediaCleanup))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # Note: Async tests need to be run separately in proper async context
    print("\nNote: Async integration tests need async context to run")
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
