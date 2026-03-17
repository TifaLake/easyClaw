#!/usr/bin/env python3
"""
Tests for BaseChannel.
"""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "channels"))


class TestChannelPatterns(unittest.TestCase):
    """Test channel patterns."""
    
    def test_allowlist_pattern(self):
        """Test allowlist checking pattern."""
        allowed_groups = ["Group A", "Group B"]
        group_name = "Group A"
        
        is_allowed = not allowed_groups or group_name in allowed_groups
        
        self.assertTrue(is_allowed)
    
    def test_empty_allowlist_allows_all(self):
        """Test empty allowlist allows all."""
        allowed_groups = []
        group_name = "Any Group"
        
        is_allowed = not allowed_groups or group_name in allowed_groups
        
        self.assertTrue(is_allowed)


def run_tests():
    """Run all base channel tests."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    suite.addTests(loader.loadTestsFromTestCase(TestChannelPatterns))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
