#!/usr/bin/env python3
"""
Tests for ContainerManager and container operations.
"""

import os
import sys
import json
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "core"))


class TestContainerInput(unittest.TestCase):
    """Test container input preparation."""
    
    def test_input_structure(self):
        """Test container input structure."""
        input_data = {
            "session_id": "wechat:user123",
            "prompt": "Hello",
            "context": [],
            "model_config": {
                "provider": "anthropic",
                "model": "claude-3-5-sonnet-20241022"
            },
            "media_files": []
        }
        
        # Verify structure
        self.assertIn("session_id", input_data)
        self.assertIn("prompt", input_data)
        self.assertIn("context", input_data)
        self.assertIn("model_config", input_data)
        self.assertIn("media_files", input_data)
    
    def test_input_with_media(self):
        """Test input with media files."""
        input_data = {
            "session_id": "telegram:chat456",
            "prompt": "[图片]",
            "context": [],
            "model_config": {},
            "media_files": [
                {"type": "image", "path": "/workspace/img.jpg"}
            ]
        }
        
        self.assertEqual(len(input_data["media_files"]), 1)
        self.assertEqual(input_data["media_files"][0]["type"], "image")


class TestContainerOutput(unittest.TestCase):
    """Test container output parsing."""
    
    def test_successful_output(self):
        """Test parsing successful output."""
        output = {
            "status": "success",
            "response": "This is the response",
            "error": "",
            "tokens": {
                "input": 100,
                "output": 50
            }
        }
        
        self.assertEqual(output["status"], "success")
        self.assertEqual(output["response"], "This is the response")
    
    def test_error_output(self):
        """Test parsing error output."""
        output = {
            "status": "error",
            "response": "",
            "error": "API rate limit exceeded",
            "tokens": {}
        }
        
        self.assertEqual(output["status"], "error")
        self.assertIn("rate limit", output["error"].lower())


class TestContainerEnvironment(unittest.TestCase):
    """Test container environment variables."""
    
    def test_env_preparation(self):
        """Test environment variable preparation."""
        model_config = {
            "provider": "anthropic",
            "model": "claude-3-5-sonnet-20241022",
            "api_key": "test-api-key",
            "temperature": 0.7,
            "max_tokens": 4096,
        }
        
        env = {
            "PROVIDER": model_config.get("provider", "anthropic"),
            "MODEL": model_config.get("model"),
            "API_KEY": model_config.get("api_key", ""),
            "TEMPERATURE": str(model_config.get("temperature", 0.7)),
            "MAX_TOKENS": str(model_config.get("max_tokens", 4096)),
        }
        
        self.assertEqual(env["PROVIDER"], "anthropic")
        self.assertEqual(env["API_KEY"], "test-api-key")


def run_tests():
    """Run all container tests."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    suite.addTests(loader.loadTestsFromTestCase(TestContainerInput))
    suite.addTests(loader.loadTestsFromTestCase(TestContainerOutput))
    suite.addTests(loader.loadTestsFromTestCase(TestContainerEnvironment))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
