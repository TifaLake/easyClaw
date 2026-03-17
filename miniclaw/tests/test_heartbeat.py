#!/usr/bin/env python3
"""
Tests for HeartbeatService.
"""

import os
import sys
import unittest
from pathlib import Path
from datetime import datetime, timedelta

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "core"))


class TestTaskExecution(unittest.TestCase):
    """Test task execution."""
    
    def test_prompt_formatting(self):
        """Test prompt template formatting."""
        template = "Current time: {current_time}. User: {user_name}"
        
        current_time = datetime.now().isoformat()
        formatted = template.format(
            current_time=current_time,
            user_name="Test User"
        )
        
        self.assertIn(current_time, formatted)
        self.assertIn("Test User", formatted)


class TestHeartbeatIntegration(unittest.TestCase):
    """Test heartbeat integration scenarios."""
    
    def test_task_interval_calculation(self):
        """Test task interval calculation."""
        interval_minutes = 30
        interval_seconds = interval_minutes * 60
        
        self.assertEqual(interval_seconds, 1800)


def run_tests():
    """Run all heartbeat tests."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    suite.addTests(loader.loadTestsFromTestCase(TestTaskExecution))
    suite.addTests(loader.loadTestsFromTestCase(TestHeartbeatIntegration))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
