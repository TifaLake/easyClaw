"""
Pytest configuration for MiniClaw tests.
"""

import os
import sys
import pytest
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))


@pytest.fixture
def temp_workspace(tmp_path):
    """Create a temporary workspace for tests."""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    return workspace


@pytest.fixture
def mock_config(temp_workspace):
    """Create a mock configuration for tests."""
    return {
        "workspace": str(temp_workspace),
        "model": "claude-3-5-sonnet-20241022",
        "provider": "anthropic",
        "providers": {
            "anthropic": {
                "api_key": "test-api-key",
                "temperature": 0.7,
                "max_tokens": 4096
            },
            "openai": {
                "api_key": "test-openai-key",
                "temperature": 0.7
            }
        },
        "channels": [],
        "heartbeat_interval": 300,
        "memory_threshold": 30000
    }


@pytest.fixture
def sample_image(temp_workspace):
    """Create a sample image file for testing."""
    image_path = temp_workspace / "test_image.jpg"
    # Create a minimal JPEG-like file (not valid JPEG but sufficient for tests)
    image_path.write_bytes(b"\xff\xd8\xff\xe0fake image data\xff\xd9")
    return image_path


@pytest.fixture
def sample_audio(temp_workspace):
    """Create a sample audio file for testing."""
    audio_path = temp_workspace / "test_audio.mp3"
    # Create a minimal MP3-like file
    audio_path.write_bytes(b"ID3\x04\x00fake audio data")
    return audio_path


@pytest.fixture
def mock_wechat_message():
    """Create a mock WeChat message."""
    return {
        'MsgId': 'wx_msg_123',
        'FromUserName': 'user123',
        'ToUserName': 'bot123',
        'ActualNickName': 'Test User',
        'ActualUserName': 'wxid_123',
        'Content': 'Hello',
        'User': {'NickName': 'Test Group'},
        'IsAt': True
    }


@pytest.fixture
def mock_telegram_update():
    """Create a mock Telegram update."""
    from unittest.mock import MagicMock
    
    update = MagicMock()
    update.effective_message.message_id = 12345
    update.effective_message.text = "Hello bot"
    update.effective_message.caption = None
    update.effective_message.photo = None
    update.effective_message.voice = None
    
    update.effective_user.id = 987654
    update.effective_user.username = "testuser"
    update.effective_user.first_name = "Test"
    
    update.effective_chat.id = 123456
    update.effective_chat.type = "private"
    
    return update


@pytest.fixture
def mock_feishu_event():
    """Create a mock Feishu event."""
    from unittest.mock import MagicMock
    
    event = MagicMock()
    event.event.message.message_id = "om_123"
    event.event.message.message_type = "text"
    event.event.message.content = '{"text": "Hello"}'
    event.event.message.chat_type = "p2p"
    event.event.message.chat_id = "oc_xxx"
    event.event.message.create_time = "1710500000000"
    event.event.message.mentions = []
    
    event.event.sender.sender_type = "user"
    event.event.sender.sender_id.open_id = "ou_xxx"
    event.event.sender.sender_id.name = "Test User"
    
    return event


@pytest.fixture(autouse=True)
def clean_env():
    """Clean environment variables before each test."""
    # Store original env
    original_env = dict(os.environ)
    
    yield
    
    # Restore original env
    os.environ.clear()
    os.environ.update(original_env)
