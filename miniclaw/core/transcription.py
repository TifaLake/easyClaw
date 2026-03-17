"""
Audio transcription using Whisper.
Supports multiple providers: OpenAI, Groq, local Whisper.
"""

import os
import tempfile
from pathlib import Path
from typing import Optional, Dict, Any


class TranscriptionProvider:
    """Base class for transcription providers."""
    
    name: str = ""
    
    async def transcribe(self, audio_path: str) -> str:
        """Transcribe audio file to text."""
        raise NotImplementedError


class OpenAIWhisperProvider(TranscriptionProvider):
    """OpenAI Whisper API provider."""
    
    name = "openai_whisper"
    
    def __init__(self, api_key: str, api_base: Optional[str] = None):
        self.api_key = api_key
        self.api_base = api_base or "https://api.openai.com/v1"
    
    async def transcribe(self, audio_path: str) -> str:
        """Transcribe using OpenAI Whisper API."""
        try:
            import openai
            
            client = openai.OpenAI(
                api_key=self.api_key,
                base_url=self.api_base
            )
            
            with open(audio_path, "rb") as audio_file:
                response = client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio_file
                )
            
            return response.text or ""
            
        except Exception as e:
            return f"[Transcription failed: {e}]"


class GroqWhisperProvider(TranscriptionProvider):
    """Groq Whisper provider (free tier available)."""
    
    name = "groq_whisper"
    
    def __init__(self, api_key: str):
        self.api_key = api_key
    
    async def transcribe(self, audio_path: str) -> str:
        """Transcribe using Groq API (fast)."""
        try:
            import openai
            
            client = openai.OpenAI(
                api_key=self.api_key,
                base_url="https://api.groq.com/openai/v1"
            )
            
            with open(audio_path, "rb") as audio_file:
                response = client.audio.transcriptions.create(
                    model="whisper-large-v3",
                    file=audio_file
                )
            
            return response.text or ""
            
        except Exception as e:
            return f"[Transcription failed: {e}]"


class LocalWhisperProvider(TranscriptionProvider):
    """Local Whisper provider (requires whisper installed)."""
    
    name = "local_whisper"
    
    def __init__(self, model: str = "base"):
        self.model = model
        self._whisper = None
    
    def _load_whisper(self):
        """Lazy load whisper."""
        if self._whisper is None:
            try:
                import whisper
                self._whisper = whisper.load_model(self.model)
            except ImportError:
                raise ImportError("Local whisper requires 'openai-whisper'. Install with: pip install openai-whisper")
        return self._whisper
    
    async def transcribe(self, audio_path: str) -> str:
        """Transcribe using local Whisper model."""
        try:
            import asyncio
            
            model = self._load_whisper()
            
            # Run in thread pool since whisper is CPU-intensive
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                model.transcribe,
                audio_path
            )
            
            return result.get("text", "")
            
        except Exception as e:
            return f"[Transcription failed: {e}]"


class TranscriptionManager:
    """Manager for transcription providers."""
    
    PROVIDERS = {
        "openai": OpenAIWhisperProvider,
        "groq": GroqWhisperProvider,
        "local": LocalWhisperProvider,
    }
    
    def __init__(self):
        self._providers: Dict[str, TranscriptionProvider] = {}
        self._default: Optional[str] = None
    
    def register(self, name: str, provider: TranscriptionProvider, default: bool = False):
        """Register a transcription provider."""
        self._providers[name] = provider
        if default or self._default is None:
            self._default = name
        print(f"[Transcription] Registered provider: {name}")
    
    async def transcribe(self, audio_path: str, provider: Optional[str] = None) -> str:
        """
        Transcribe audio file.
        
        Args:
            audio_path: Path to audio file
            provider: Provider name (uses default if not specified)
        
        Returns:
            Transcribed text
        """
        prov_name = provider or self._default
        
        if not prov_name:
            return "[No transcription provider configured]"
        
        prov = self._providers.get(prov_name)
        if not prov:
            return f"[Unknown transcription provider: {prov_name}]"
        
        return await prov.transcribe(audio_path)
    
    def is_configured(self) -> bool:
        """Check if any provider is configured."""
        return len(self._providers) > 0


# Global instance
transcription_manager = TranscriptionManager()


def setup_transcription(config: Dict[str, Any]):
    """Setup transcription from config."""
    global transcription_manager
    
    # OpenAI Whisper
    if config.get("openai", {}).get("api_key"):
        transcription_manager.register(
            "openai",
            OpenAIWhisperProvider(config["openai"]["api_key"]),
            default=True
        )
    
    # Groq (fast, free tier)
    if config.get("groq", {}).get("api_key"):
        transcription_manager.register(
            "groq",
            GroqWhisperProvider(config["groq"]["api_key"]),
            default=not config.get("openai", {}).get("api_key")
        )
    
    # Local (if requested)
    if config.get("local", {}).get("enabled", False):
        transcription_manager.register(
            "local",
            LocalWhisperProvider(config["local"].get("model", "base"))
        )
