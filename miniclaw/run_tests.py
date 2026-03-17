#!/usr/bin/env python3
"""
Test runner for MiniClaw.

Usage:
    python run_tests.py              # Run all tests
    python run_tests.py unit         # Run unit tests only
    python run_tests.py integration  # Run integration tests only
    python run_tests.py media        # Run media tests only
    python run_tests.py -v           # Verbose mode
"""

import sys
import unittest
import argparse
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))


def run_unit_tests(verbose=False):
    """Run unit tests."""
    print("=" * 60)
    print("Running Unit Tests")
    print("=" * 60)
    
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Import test modules
    try:
        from tests.test_media import (
            TestMediaMessage,
            TestMediaProcessing,
            TestContainerMediaHandling,
            TestChannelMediaHandlers,
            TestVisionModelSupport,
            TestMediaErrorHandling
        )
        from tests.test_database import TestDatabase, TestDatabaseErrorHandling
        from tests.test_memory import TestMemoryConsolidator, TestSimpleMemoryManager
        from tests.test_providers import (
            TestProviderManager, TestAnthropicProvider, TestOpenAIProvider
        )
        from tests.test_agent import TestAgentOrchestrator, TestContextFormatting
        from tests.test_container import TestContainerManager
        from tests.test_tools import TestToolRegistry, TestPathSecurity
        from tests.test_heartbeat import TestHeartbeatTask, TestHeartbeatService
        from tests.test_mcp import TestMCPTool, TestMCPManager
        from tests.test_subagent import TestSubagentTask, TestSubagentManager
        from tests.test_transcription import TestOpenAIWhisperProvider
        from tests.test_channels_base import TestBaseChannel, TestChannelAllowlists
        
        # Media tests
        suite.addTests(loader.loadTestsFromTestCase(TestMediaMessage))
        suite.addTests(loader.loadTestsFromTestCase(TestMediaProcessing))
        suite.addTests(loader.loadTestsFromTestCase(TestContainerMediaHandling))
        suite.addTests(loader.loadTestsFromTestCase(TestChannelMediaHandlers))
        suite.addTests(loader.loadTestsFromTestCase(TestVisionModelSupport))
        suite.addTests(loader.loadTestsFromTestCase(TestMediaErrorHandling))
        
        # Database tests
        suite.addTests(loader.loadTestsFromTestCase(TestDatabase))
        suite.addTests(loader.loadTestsFromTestCase(TestDatabaseErrorHandling))
        
        # Memory tests
        suite.addTests(loader.loadTestsFromTestCase(TestMemoryConsolidator))
        suite.addTests(loader.loadTestsFromTestCase(TestSimpleMemoryManager))
        
        # Provider tests
        suite.addTests(loader.loadTestsFromTestCase(TestProviderManager))
        suite.addTests(loader.loadTestsFromTestCase(TestAnthropicProvider))
        suite.addTests(loader.loadTestsFromTestCase(TestOpenAIProvider))
        
        # Agent tests
        suite.addTests(loader.loadTestsFromTestCase(TestAgentOrchestrator))
        suite.addTests(loader.loadTestsFromTestCase(TestContextFormatting))
        
        # Container tests
        suite.addTests(loader.loadTestsFromTestCase(TestContainerManager))
        
        # Tool tests
        suite.addTests(loader.loadTestsFromTestCase(TestToolRegistry))
        suite.addTests(loader.loadTestsFromTestCase(TestPathSecurity))
        
        # Heartbeat tests
        suite.addTests(loader.loadTestsFromTestCase(TestHeartbeatTask))
        suite.addTests(loader.loadTestsFromTestCase(TestHeartbeatService))
        
        # MCP tests
        suite.addTests(loader.loadTestsFromTestCase(TestMCPTool))
        suite.addTests(loader.loadTestsFromTestCase(TestMCPManager))
        
        # Subagent tests
        suite.addTests(loader.loadTestsFromTestCase(TestSubagentTask))
        suite.addTests(loader.loadTestsFromTestCase(TestSubagentManager))
        
        # Transcription tests
        suite.addTests(loader.loadTestsFromTestCase(TestOpenAIWhisperProvider))
        
        # Channel base tests
        suite.addTests(loader.loadTestsFromTestCase(TestBaseChannel))
        suite.addTests(loader.loadTestsFromTestCase(TestChannelAllowlists))
        
    except ImportError as e:
        print(f"Warning: Could not load some unit tests: {e}")
        import traceback
        traceback.print_exc()
    
    runner = unittest.TextTestRunner(verbosity=2 if verbose else 1)
    result = runner.run(suite)
    
    return result.wasSuccessful()


def run_container_tests(verbose=False):
    """Run container runner tests."""
    print("\n" + "=" * 60)
    print("Running Container Runner Tests")
    print("=" * 60)
    
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    try:
        from tests.test_container_runner import (
            TestContainerAgentMedia,
            TestAnthropicMultimodalConversion,
            TestMediaInputData,
            TestWhisperLanguageDetection
        )
        
        suite.addTests(loader.loadTestsFromTestCase(TestContainerAgentMedia))
        suite.addTests(loader.loadTestsFromTestCase(TestAnthropicMultimodalConversion))
        suite.addTests(loader.loadTestsFromTestCase(TestMediaInputData))
        suite.addTests(loader.loadTestsFromTestCase(TestWhisperLanguageDetection))
        
    except ImportError as e:
        print(f"Warning: Could not load container tests: {e}")
    
    runner = unittest.TextTestRunner(verbosity=2 if verbose else 1)
    result = runner.run(suite)
    
    return result.wasSuccessful()


def run_channel_tests(verbose=False):
    """Run channel media tests."""
    print("\n" + "=" * 60)
    print("Running Channel Media Tests")
    print("=" * 60)
    
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    try:
        from tests.test_channels_media import (
            TestWeChatMedia,
            TestTelegramMedia,
            TestFeishuMedia,
            TestChannelMediaIntegration
        )
        
        suite.addTests(loader.loadTestsFromTestCase(TestWeChatMedia))
        suite.addTests(loader.loadTestsFromTestCase(TestTelegramMedia))
        suite.addTests(loader.loadTestsFromTestCase(TestFeishuMedia))
        suite.addTests(loader.loadTestsFromTestCase(TestChannelMediaIntegration))
        
    except ImportError as e:
        print(f"Warning: Could not load channel tests: {e}")
    
    runner = unittest.TextTestRunner(verbosity=2 if verbose else 1)
    result = runner.run(suite)
    
    return result.wasSuccessful()


def run_integration_tests(verbose=False):
    """Run integration tests."""
    print("\n" + "=" * 60)
    print("Running Integration Tests")
    print("=" * 60)
    
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    try:
        from tests.test_integration import (
            TestContainerMediaProcessing,
            TestMultiModalModels,
            TestMediaCleanup
        )
        
        suite.addTests(loader.loadTestsFromTestCase(TestContainerMediaProcessing))
        suite.addTests(loader.loadTestsFromTestCase(TestMultiModalModels))
        suite.addTests(loader.loadTestsFromTestCase(TestMediaCleanup))
        
    except ImportError as e:
        print(f"Warning: Could not load integration tests: {e}")
    
    runner = unittest.TextTestRunner(verbosity=2 if verbose else 1)
    result = runner.run(suite)
    
    return result.wasSuccessful()


def run_all_tests(verbose=False):
    """Run all tests."""
    results = []
    
    results.append(("Unit Tests", run_unit_tests(verbose)))
    results.append(("Container Tests", run_container_tests(verbose)))
    results.append(("Channel Tests", run_channel_tests(verbose)))
    results.append(("Integration Tests", run_integration_tests(verbose)))
    
    print("\n" + "=" * 60)
    print("Test Summary")
    print("=" * 60)
    
    all_passed = True
    for name, passed in results:
        status = "✓ PASSED" if passed else "✗ FAILED"
        print(f"{status}: {name}")
        if not passed:
            all_passed = False
    
    print("=" * 60)
    
    return all_passed


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Run MiniClaw tests")
    parser.add_argument(
        "category",
        nargs="?",
        choices=["unit", "container", "channel", "media", "integration", "all"],
        default="all",
        help="Test category to run"
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Verbose output"
    )
    
    args = parser.parse_args()
    
    print("MiniClaw Test Runner")
    print("=" * 60)
    
    if args.category == "unit":
        success = run_unit_tests(args.verbose)
    elif args.category == "container":
        success = run_container_tests(args.verbose)
    elif args.category == "channel":
        success = run_channel_tests(args.verbose)
    elif args.category == "media":
        # Run all media-related tests
        success = run_unit_tests(args.verbose) and run_channel_tests(args.verbose)
    elif args.category == "integration":
        success = run_integration_tests(args.verbose)
    else:
        success = run_all_tests(args.verbose)
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
