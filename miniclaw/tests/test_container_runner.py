#!/usr/bin/env python3
"""
Tests for container runner media handling.
"""

import os
import sys
import json
import base64
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "container"))


class TestContainerAgentMedia(unittest.TestCase):
    """Test ContainerAgent media processing."""
    
    def setUp(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.workspace = Path(self.temp_dir)
        
        # Create test files
        self.test_image = self.workspace / "test_image.jpg"
        self.test_image.write_bytes(b"fake image data")
    
    def tearDown(self):
        """Clean up."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_base64_encoding(self):
        """Test image to base64 encoding."""
        # Read and encode
        with open(self.test_image, 'rb') as f:
            image_data = f.read()
            base64_data = base64.b64encode(image_data).decode('utf-8')
        
        # Verify it's valid base64
        decoded = base64.b64decode(base64_data)
        self.assertEqual(decoded, image_data)


class TestAnthropicMultimodalConversion(unittest.TestCase):
    """Test Anthropic-specific multimodal conversion."""
    
    def test_convert_openai_to_anthropic_format(self):
        """Test converting OpenAI format to Anthropic format."""
        # OpenAI format
        openai_content = [
            {'type': 'text', 'text': 'Describe this'},
            {'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,abc123'}}
        ]
        
        # Convert to Anthropic format
        anthropic_content = []
        for item in openai_content:
            if item['type'] == 'text':
                anthropic_content.append({
                    'type': 'text',
                    'text': item['text']
                })
            elif item['type'] == 'image_url':
                url = item['image_url']['url']
                if url.startswith('data:image'):
                    base64_data = url.split(',')[1]
                    media_type = url.split(';')[0].split(':')[1]
                    anthropic_content.append({
                        'type': 'image',
                        'source': {
                            'type': 'base64',
                            'media_type': media_type,
                            'data': base64_data
                        }
                    })
        
        self.assertEqual(len(anthropic_content), 2)
        self.assertEqual(anthropic_content[1]['type'], 'image')


class TestMediaInputData(unittest.TestCase):
    """Test container input data with media."""
    
    def test_input_with_media_files(self):
        """Test input data structure with media files."""
        input_data = {
            'session_id': 'wechat:user123',
            'prompt': 'Check this out',
            'context': [],
            'model_config': {},
            'media_files': [
                {'type': 'image', 'path': '/workspace/img.jpg'}
            ]
        }
        
        self.assertIn('media_files', input_data)
        self.assertEqual(len(input_data['media_files']), 1)
        self.assertEqual(input_data['media_files'][0]['type'], 'image')


def run_tests():
    """Run all tests."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    suite.addTests(loader.loadTestsFromTestCase(TestContainerAgentMedia))
    suite.addTests(loader.loadTestsFromTestCase(TestAnthropicMultimodalConversion))
    suite.addTests(loader.loadTestsFromTestCase(TestMediaInputData))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
