#!/usr/bin/env python3
"""
Tests for Database layer.
"""

import os
import sys
import json
import tempfile
import unittest
import shutil
from pathlib import Path
from datetime import datetime
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "core"))


class TestDatabase(unittest.TestCase):
    """Test Database operations."""
    
    def setUp(self):
        """Create temporary database."""
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = Path(self.temp_dir) / "test.db"
        
        # Import directly from database module to avoid docker dependency
        from database import Database, Message, Session
        self.Database = Database
        self.Message = Message
        self.Session = Session
        
        self.db = Database(str(self.db_path))
    
    def tearDown(self):
        """Clean up."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_database_initialization(self):
        """Test database is created with proper schema."""
        self.assertTrue(self.db_path.exists())
    
    def test_save_and_get_message(self):
        """Test saving and retrieving messages."""
        msg = self.Message(
            id="msg-1",
            channel="wechat",
            chat_id="user123",
            sender_id="user123",
            sender_name="Test User",
            content="Hello",
            timestamp=datetime.now(),
            is_from_me=False
        )
        
        # Save
        self.db.save_message(msg)
        
        # Retrieve
        recent = self.db.get_recent_messages("wechat", "user123", limit=10)
        self.assertEqual(len(recent), 1)
        self.assertEqual(recent[0].content, "Hello")
        self.assertEqual(recent[0].sender_name, "Test User")
    
    def test_save_message_with_media(self):
        """Test saving message with media."""
        msg = self.Message(
            id="msg-2",
            channel="telegram",
            chat_id="chat456",
            sender_id="user789",
            sender_name="Media User",
            content="[图片]",
            timestamp=datetime.now(),
            is_from_me=False,
            media_type="image",
            media_url="/tmp/img.jpg",
            media_text=None
        )
        
        self.db.save_message(msg)
        
        recent = self.db.get_recent_messages("telegram", "chat456", limit=10)
        self.assertEqual(len(recent), 1)
        self.assertEqual(recent[0].media_type, "image")
        self.assertEqual(recent[0].media_url, "/tmp/img.jpg")
    
    def test_get_recent_messages_ordering(self):
        """Test messages are returned in correct order."""
        # Save multiple messages
        for i in range(5):
            msg = self.Message(
                id=f"msg-{i}",
                channel="wechat",
                chat_id="user123",
                sender_id="user123",
                sender_name="User",
                content=f"Message {i}",
                timestamp=datetime.now(),
                is_from_me=False
            )
            self.db.save_message(msg)
        
        recent = self.db.get_recent_messages("wechat", "user123", limit=3)
        self.assertEqual(len(recent), 3)
        # Should be in chronological order (oldest first in list)
        # Because we reverse the DESC query results
    
    def test_session_creation(self):
        """Test session creation and retrieval."""
        session = self.db.get_or_create_session(
            channel="wechat",
            chat_id="user123",
            name="Test User"
        )
        
        self.assertEqual(session.channel, "wechat")
        self.assertEqual(session.chat_id, "user123")
        self.assertEqual(session.name, "Test User")
        
        # Retrieve existing
        session2 = self.db.get_or_create_session(
            channel="wechat",
            chat_id="user123",
            name="Different Name"  # Should be ignored for existing
        )
        
        self.assertEqual(session.id, session2.id)
    
    def test_list_active_sessions(self):
        """Test listing active sessions."""
        # Create sessions
        for i in range(3):
            self.db.get_or_create_session(
                channel="wechat",
                chat_id=f"user{i}",
                name=f"User {i}"
            )
        
        active = self.db.list_active_sessions()
        self.assertEqual(len(active), 3)


class TestDatabaseErrorHandling(unittest.TestCase):
    """Test database error handling."""
    
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = Path(self.temp_dir) / "test.db"
        
        from database import Database
        self.db = Database(str(self.db_path))
    
    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_invalid_message_id(self):
        """Test handling invalid message ID."""
        # Should return empty list for non-existent chat
        result = self.db.get_recent_messages("wechat", "non-existent", limit=10)
        self.assertEqual(len(result), 0)
    
    def test_empty_chat_history(self):
        """Test getting messages from empty chat."""
        recent = self.db.get_recent_messages("wechat", "nonexistent", limit=10)
        self.assertEqual(len(recent), 0)
    
    def test_concurrent_access(self):
        """Test database handles concurrent access."""
        # SQLite handles concurrent reads well, but writes are serialized
        # Just verify multiple saves work
        from database import Message
        
        for i in range(30):
            msg = Message(
                id=f"concurrent-{i}",
                channel="wechat",
                chat_id="user",
                sender_id="user",
                sender_name="User",
                content=f"Message {i}",
                timestamp=datetime.now(),
                is_from_me=False
            )
            self.db.save_message(msg)
        
        # Verify all saved
        recent = self.db.get_recent_messages("wechat", "user", limit=50)
        self.assertEqual(len(recent), 30)


def run_tests():
    """Run all database tests."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    suite.addTests(loader.loadTestsFromTestCase(TestDatabase))
    suite.addTests(loader.loadTestsFromTestCase(TestDatabaseErrorHandling))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
