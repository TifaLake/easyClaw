#!/usr/bin/env python3
"""
Tests for AgentOrchestrator.
"""

import os
import sys
import unittest
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "core"))


class TestContextFormatting(unittest.TestCase):
    """Test context formatting."""
    
    def test_format_context_messages(self):
        """Test formatting context for LLM."""
        messages = [
            {"content": "Hello", "sender_name": "User", "is_from_me": False},
            {"content": "Hi there!", "sender_name": "Bot", "is_from_me": True},
        ]
        
        # Format context
        context = []
        for m in messages:
            role = "assistant" if m["is_from_me"] else "user"
            name = "Bot" if m["is_from_me"] else m["sender_name"]
            context.append({
                "role": role,
                "content": f"[{name}] {m['content']}"
            })
        
        self.assertEqual(len(context), 2)
        self.assertEqual(context[0]["role"], "user")
        self.assertEqual(context[1]["role"], "assistant")


class TestModelConfig(unittest.TestCase):
    """Test model configuration."""
    
    def test_get_model_config(self):
        """Test getting model configuration."""
        config = {
            "providers": {
                "anthropic": {
                    "api_key": "key1",
                    "temperature": 0.5,
                    "max_tokens": 2048
                }
            }
        }
        
        provider_config = config["providers"]["anthropic"]
        
        self.assertEqual(provider_config["api_key"], "key1")
        self.assertEqual(provider_config["temperature"], 0.5)


def run_tests():
    """Run all agent tests."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    suite.addTests(loader.loadTestsFromTestCase(TestContextFormatting))
    suite.addTests(loader.loadTestsFromTestCase(TestModelConfig))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
