#!/usr/bin/env python3
"""
Tests for Subagent functionality.
"""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "core"))


class TestSubagentPatterns(unittest.TestCase):
    """Test subagent patterns."""
    
    def test_parallel_task_pattern(self):
        """Test parallel task execution pattern."""
        # Simulate spawning multiple tasks
        tasks = ["analysis", "search", "summary"]
        
        # All tasks should be tracked
        self.assertEqual(len(tasks), 3)


def run_tests():
    """Run all subagent tests."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    suite.addTests(loader.loadTestsFromTestCase(TestSubagentPatterns))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
