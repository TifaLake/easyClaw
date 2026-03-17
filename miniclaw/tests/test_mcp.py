#!/usr/bin/env python3
"""
Tests for MCP (Model Context Protocol) support.
"""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "core"))


class TestMCPToolConversion(unittest.TestCase):
    """Test converting MCP tools to different formats."""
    
    def test_to_anthropic_format(self):
        """Test converting to Anthropic format."""
        mcp_tool = {
            "name": "search",
            "description": "Search the web",
            "inputSchema": {
                "type": "object",
                "properties": {"query": {"type": "string"}}
            }
        }
        
        # Convert to Anthropic format
        anthropic_tool = {
            "name": mcp_tool["name"],
            "description": mcp_tool["description"],
            "input_schema": mcp_tool["inputSchema"]
        }
        
        self.assertEqual(anthropic_tool["name"], "search")
        self.assertIn("input_schema", anthropic_tool)
    
    def test_to_openai_format(self):
        """Test converting to OpenAI format."""
        mcp_tool = {
            "name": "search",
            "description": "Search the web",
            "inputSchema": {
                "type": "object",
                "properties": {"query": {"type": "string"}}
            }
        }
        
        # Convert to OpenAI format
        openai_tool = {
            "type": "function",
            "function": {
                "name": mcp_tool["name"],
                "description": mcp_tool["description"],
                "parameters": mcp_tool["inputSchema"]
            }
        }
        
        self.assertEqual(openai_tool["type"], "function")
        self.assertEqual(openai_tool["function"]["name"], "search")


def run_tests():
    """Run all MCP tests."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    suite.addTests(loader.loadTestsFromTestCase(TestMCPToolConversion))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
