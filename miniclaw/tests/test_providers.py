#!/usr/bin/env python3
"""
Tests for LLM Providers.
"""

import os
import sys
import json
import unittest
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock, AsyncMock

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "core"))


class TestProviderManager(unittest.TestCase):
    """Test ProviderManager."""
    
    def setUp(self):
        """Set up."""
        from providers import ProviderManager
        self.ProviderManager = ProviderManager
        self.manager = ProviderManager()
    
    def test_list_available_providers(self):
        """Test listing available providers."""
        providers = self.manager.list_providers()
        
        self.assertIn("anthropic", providers)
        self.assertIn("openai", providers)
        self.assertIn("deepseek", providers)
    
    def test_provider_registration(self):
        """Test registering a provider."""
        provider = self.manager.register_provider(
            name="anthropic",
            api_key="test-key"
        )
        
        self.assertIsNotNone(provider)
        
        # Should be retrievable
        retrieved = self.manager.get_provider("anthropic")
        self.assertIsNotNone(retrieved)
    
    def test_register_unknown_provider(self):
        """Test registering unknown provider raises error."""
        with self.assertRaises(ValueError) as ctx:
            self.manager.register_provider(
                name="unknown",
                api_key="test"
            )
        
        self.assertIn("Unknown provider", str(ctx.exception))
    
    def test_list_configured_providers(self):
        """Test listing configured providers."""
        # Initially empty
        self.assertEqual(len(self.manager.list_configured()), 0)
        
        # Register one
        self.manager.register_provider("anthropic", api_key="key1")
        self.assertEqual(len(self.manager.list_configured()), 1)
    
    def test_detect_provider_from_model(self):
        """Test auto-detection of provider from model name."""
        test_cases = [
            ("claude-3-opus", "anthropic"),
            ("gpt-4", "openai"),
            ("gpt-4o", "openai"),
            ("deepseek-chat", "deepseek"),
        ]
        
        for model, expected in test_cases:
            detected = self.ProviderManager.detect_provider_from_model(model)
            self.assertEqual(detected, expected, f"Failed for {model}")
    
    def test_get_or_create_provider(self):
        """Test get_or_create provider."""
        # Create new
        provider1 = self.manager.get_or_create_provider(
            "anthropic",
            api_key="key1"
        )
        
        # Get existing
        provider2 = self.manager.get_or_create_provider(
            "anthropic",
            api_key="different-key"
        )
        
        self.assertIs(provider1, provider2)


class TestAnthropicProvider(unittest.TestCase):
    """Test AnthropicProvider."""
    
    def test_provider_creation(self):
        """Test creating Anthropic provider."""
        from providers import AnthropicProvider
        
        provider = AnthropicProvider(api_key="test-key")
        
        self.assertIsNotNone(provider)
        self.assertEqual(provider.api_key, "test-key")


class TestOpenAIProvider(unittest.TestCase):
    """Test OpenAIProvider."""
    
    def test_provider_creation(self):
        """Test creating OpenAI provider."""
        from providers import OpenAIProvider
        
        provider = OpenAIProvider(api_key="test-key")
        
        self.assertIsNotNone(provider)
        self.assertEqual(provider.api_key, "test-key")
    
    def test_custom_base_url(self):
        """Test provider with custom base URL."""
        from providers import OpenAIProvider
        
        provider = OpenAIProvider(
            api_key="test-key",
            api_base="https://custom.api.com/v1"
        )
        
        self.assertEqual(provider.api_base, "https://custom.api.com/v1")


class TestProviderFallback(unittest.TestCase):
    """Test provider fallback logic."""
    
    def setUp(self):
        """Set up."""
        from providers import ProviderManager
        self.manager = ProviderManager()
    
    def test_fallback_order(self):
        """Test fallback provider order."""
        # Register multiple providers
        self.manager.register_provider("anthropic", api_key="key1")
        self.manager.register_provider("openai", api_key="key2")
        
        # Check we have providers
        self.assertEqual(len(self.manager.list_configured()), 2)


class TestModelCompatibility(unittest.TestCase):
    """Test model compatibility checks."""
    
    def test_vision_capable_models(self):
        """Test detection of vision-capable models."""
        from providers import ProviderManager
        
        vision_models = [
            "claude-3-5-sonnet-20241022",
            "claude-3-opus-20240229",
            "gpt-4o",
            "gpt-4-turbo"
        ]
        
        for model in vision_models:
            provider = ProviderManager.detect_provider_from_model(model)
            self.assertIsNotNone(provider, f"{model} should be detected")


def run_tests():
    """Run all provider tests."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    suite.addTests(loader.loadTestsFromTestCase(TestProviderManager))
    suite.addTests(loader.loadTestsFromTestCase(TestAnthropicProvider))
    suite.addTests(loader.loadTestsFromTestCase(TestOpenAIProvider))
    suite.addTests(loader.loadTestsFromTestCase(TestProviderFallback))
    suite.addTests(loader.loadTestsFromTestCase(TestModelCompatibility))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
