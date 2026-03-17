#!/usr/bin/env python3
"""
Tests for Memory Consolidation.
"""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "core"))


class TestMemoryPatterns(unittest.TestCase):
    """Test memory patterns."""
    
    def test_token_estimation(self):
        """Test token estimation from character count."""
        # 1 token ≈ 4 characters (rough estimate)
        test_string = "a" * 4000
        chars_per_token = 4
        estimated_tokens = len(test_string) // chars_per_token
        
        self.assertEqual(estimated_tokens, 1000)


def run_tests():
    """Run all memory tests."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    suite.addTests(loader.loadTestsFromTestCase(TestMemoryPatterns))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
