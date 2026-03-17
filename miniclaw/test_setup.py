#!/usr/bin/env python3
"""
Test script to verify MiniClaw setup.
"""

import sys
import os
from pathlib import Path


def test_imports():
    """Test required imports."""
    print("Testing imports...")
    
    errors = []
    
    # Core imports
    try:
        import sqlite3
    except ImportError:
        errors.append("sqlite3 (built-in)")
    
    try:
        import docker
    except ImportError:
        errors.append("docker (pip install docker)")
    
    # Provider imports (at least one needed)
    providers_ok = False
    
    try:
        import anthropic
        print("  ✓ anthropic")
        providers_ok = True
    except ImportError:
        print("  ✗ anthropic (optional)")
    
    try:
        import openai
        print("  ✓ openai")
        providers_ok = True
    except ImportError:
        print("  ✗ openai (optional)")
    
    if not providers_ok:
        errors.append("At least one provider (anthropic or openai)")
    
    # Channel imports (optional)
    try:
        import itchat
        print("  ✓ itchat-uos (WeChat)")
    except ImportError:
        print("  ✗ itchat-uos (WeChat support)")
    
    try:
        import lark_oapi
        print("  ✓ lark-oapi (Feishu)")
    except ImportError:
        print("  ✗ lark-oapi (Feishu support)")
    
    if errors:
        print("\n❌ Missing required dependencies:")
        for e in errors:
            print(f"  - {e}")
        return False
    
    print("\n✓ All required imports OK")
    return True


def test_docker():
    """Test Docker connection."""
    print("\nTesting Docker...")
    
    try:
        import docker
        client = docker.from_env()
        version = client.version()
        print(f"  ✓ Docker connected (version: {version['Version']})")
        return True
    except Exception as e:
        print(f"  ✗ Docker error: {e}")
        print("    Make sure Docker is installed and running")
        return False


def test_config():
    """Test configuration file."""
    print("\nTesting configuration...")
    
    config_path = Path("config.py")
    if not config_path.exists():
        print("  ✗ config.py not found")
        print("    Copy config_example.py to config.py and customize")
        return False
    
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("config", config_path)
        config_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(config_module)
        
        if not hasattr(config_module, "CONFIG"):
            print("  ✗ CONFIG not defined in config.py")
            return False
        
        config = config_module.CONFIG
        
        # Check providers
        providers = config.get("providers", {})
        has_key = any(
            p.get("api_key") for p in providers.values()
        )
        
        if not has_key:
            print("  ✗ No API keys configured")
            print("    Add at least one provider API key to config.py")
            return False
        
        print(f"  ✓ Config loaded")
        print(f"  ✓ Providers: {list(providers.keys())}")
        print(f"  ✓ Channels: {config.get('channels', [])}")
        return True
        
    except Exception as e:
        print(f"  ✗ Config error: {e}")
        return False


def test_directories():
    """Test workspace directories."""
    print("\nTesting directories...")
    
    try:
        Path("./data").mkdir(exist_ok=True)
        print("  ✓ Workspace directory OK")
        return True
    except Exception as e:
        print(f"  ✗ Directory error: {e}")
        return False


def test_container_image():
    """Test container image."""
    print("\nTesting container image...")
    
    try:
        import docker
        client = docker.from_env()
        
        try:
            client.images.get("miniclaw-agent:latest")
            print("  ✓ Container image exists")
            return True
        except docker.errors.ImageNotFound:
            print("  ✗ Container image not found")
            print("    Build with: cd container && docker build -t miniclaw-agent:latest .")
            return False
            
    except Exception as e:
        print(f"  ✗ Error: {e}")
        return False


def main():
    print("=" * 50)
    print("MiniClaw Setup Test")
    print("=" * 50)
    
    results = []
    
    results.append(("Imports", test_imports()))
    results.append(("Docker", test_docker()))
    results.append(("Config", test_config()))
    results.append(("Directories", test_directories()))
    results.append(("Container Image", test_container_image()))
    
    print("\n" + "=" * 50)
    print("Summary")
    print("=" * 50)
    
    all_ok = True
    for name, ok in results:
        status = "✓" if ok else "✗"
        print(f"{status} {name}")
        if not ok:
            all_ok = False
    
    if all_ok:
        print("\n✓ All tests passed! You can run MiniClaw with:")
        print("  python miniclaw.py")
    else:
        print("\n✗ Some tests failed. Please fix the issues above.")
        sys.exit(1)


if __name__ == "__main__":
    main()
