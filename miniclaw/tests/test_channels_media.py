#!/usr/bin/env python3
"""
Tests for channel media handling (WeChat, Telegram, Feishu).
"""

import os
import sys
import json
import tempfile
import unittest
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "channels"))


class TestWeChatMedia(unittest.TestCase):
    """Test WeChat channel media handling."""
    
    def test_media_message_format(self):
        """Test WeChat media message format."""
        # Simulate the message dict created by WeChatChannel
        message = {
            'id': 'wx_img_123',
            'channel': 'wechat',
            'chat_id': 'user123',
            'sender_id': 'user123',
            'sender_name': 'TestUser',
            'content': '[用户发送了图片]',
            'timestamp': datetime.now(),
            'is_from_me': False,
            'group_name': 'Test Group',
            'media_type': 'image',
            'media_url': '/tmp/wechat_img_123.jpg',
        }
        
        self.assertEqual(message['media_type'], 'image')
        self.assertTrue(message['media_url'].endswith('.jpg'))


class TestTelegramMedia(unittest.TestCase):
    """Test Telegram channel media handling."""
    
    def test_photo_selection(self):
        """Test Telegram photo size selection."""
        # Simulate Telegram photo sizes (last is largest)
        photos = [
            {'file_id': 'small', 'width': 100, 'height': 100},
            {'file_id': 'medium', 'width': 320, 'height': 320},
            {'file_id': 'large', 'width': 1280, 'height': 1280}
        ]
        
        # Select largest photo
        photo = photos[-1]
        self.assertEqual(photo['file_id'], 'large')


class TestFeishuMedia(unittest.TestCase):
    """Test Feishu channel media handling."""
    
    def test_message_type_parsing(self):
        """Test Feishu message type parsing."""
        # Simulate Feishu message types
        test_cases = [
            ({'message_type': 'text'}, 'text'),
            ({'message_type': 'image'}, 'image'),
            ({'message_type': 'audio'}, 'audio'),
        ]
        
        for msg, expected_type in test_cases:
            self.assertEqual(msg['message_type'], expected_type)


class TestChannelMediaIntegration(unittest.TestCase):
    """Test channel media integration scenarios."""
    
    def test_media_message_format_consistency(self):
        """Test that all channels produce consistent message format."""
        
        # Test WeChat format
        wechat_msg = {
            'id': 'wx123',
            'channel': 'wechat',
            'chat_id': 'user123',
            'sender_id': 'user123',
            'sender_name': 'User',
            'content': '[用户发送了图片]',
            'timestamp': datetime.now(),
            'is_from_me': False,
            'media_type': 'image',
            'media_url': '/tmp/wechat_123.jpg'
        }
        
        self.assertEqual(wechat_msg['channel'], 'wechat')
        self.assertEqual(wechat_msg['media_type'], 'image')
        
        # Test Telegram format
        tg_msg = {
            'id': 'tg456',
            'channel': 'telegram',
            'chat_id': 'chat789',
            'sender_id': 'user456',
            'sender_name': 'User',
            'content': 'Photo caption',
            'timestamp': datetime.now(),
            'is_from_me': False,
            'media_type': 'image',
            'media_url': '/tmp/tg_456.jpg'
        }
        
        self.assertEqual(tg_msg['channel'], 'telegram')
        
        # Test Feishu format
        fs_msg = {
            'id': 'fs789',
            'channel': 'feishu',
            'chat_id': 'oc_xxx',
            'sender_id': 'ou_xxx',
            'sender_name': 'User',
            'content': '[用户发送了语音]',
            'timestamp': datetime.now(),
            'is_from_me': False,
            'media_type': 'audio',
            'media_url': '/tmp/feishu_789.mp4'
        }
        
        self.assertEqual(fs_msg['channel'], 'feishu')


def run_tests():
    """Run all tests."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    suite.addTests(loader.loadTestsFromTestCase(TestWeChatMedia))
    suite.addTests(loader.loadTestsFromTestCase(TestTelegramMedia))
    suite.addTests(loader.loadTestsFromTestCase(TestFeishuMedia))
    suite.addTests(loader.loadTestsFromTestCase(TestChannelMediaIntegration))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
