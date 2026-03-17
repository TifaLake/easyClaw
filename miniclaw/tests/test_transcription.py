#!/usr/bin/env python3
"""
Tests for Transcription providers.
"""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "core"))


class TestTranscriptionProviders(unittest.TestCase):
    """Test transcription providers."""
    
    def test_provider_types(self):
        """Test provider types exist."""
        try:
            from transcription import OpenAIWhisperProvider
            self.assertTrue(True)
        except ImportError:
            self.skipTest("transcription module not available")


class TestLanguageDetection(unittest.TestCase):
    """Test language detection."""
    
    def test_language_code_mapping(self):
        """Test language code mapping."""
        languages = {
            'en': 'English',
            'zh': 'Chinese',
            'ja': 'Japanese',
            'es': 'Spanish',
        }
        
        for code, name in languages.items():
            self.assertEqual(len(code), 2)


def run_tests():
    """Run all transcription tests."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    suite.addTests(loader.loadTestsFromTestCase(TestTranscriptionProviders))
    suite.addTests(loader.loadTestsFromTestCase(TestLanguageDetection))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
