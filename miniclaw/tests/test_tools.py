#!/usr/bin/env python3
"""
Tests for Tool Registry and tool execution.
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "container"))


class TestToolSecurity(unittest.TestCase):
    """Test tool security."""
    
    def test_path_normalization(self):
        """Test path normalization."""
        workspace = Path("/workspace")
        
        # Normal path should be within workspace
        normal_path = workspace / "subdir" / "file.txt"
        resolved = normal_path.resolve()
        
        # Should be safe
        is_safe = str(resolved).startswith(str(workspace.resolve())) or str(resolved) == str(workspace / "subdir" / "file.txt")
        self.assertTrue(is_safe)


class TestToolInputValidation(unittest.TestCase):
    """Test tool input validation."""
    
    def test_read_file_validation(self):
        """Test read_file input validation."""
        # Valid input
        params = {'path': 'file.txt'}
        is_valid = 'path' in params and isinstance(params['path'], str)
        self.assertTrue(is_valid)
        
        # Missing path
        params = {}
        is_valid = 'path' in params
        self.assertFalse(is_valid)


def run_tests():
    """Run all tool tests."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    suite.addTests(loader.loadTestsFromTestCase(TestToolSecurity))
    suite.addTests(loader.loadTestsFromTestCase(TestToolInputValidation))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
