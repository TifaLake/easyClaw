"""
Multi-model provider support for MiniClaw.
Supports: Anthropic (Claude), OpenAI, DeepSeek, OpenRouter, etc.
"""

import os
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any, AsyncIterator
import asyncio

import httpx


@dataclass
class ToolCall:
    """A tool call from the model."""
    id: str
    name: str
    arguments: Dict[str, Any]


@dataclass
class LLMResponse:
    """Response from LLM."""
    content: str
    tool_calls: List[ToolCall] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    model: str = ""
    provider: str = ""
    finish_reason: str = "stop"
    error: Optional[str] = None
    
    @property
    def has_tool_calls(self) -> bool:
        return len(self.tool_calls) > 0


class BaseProvider(ABC):
    """Base class for LLM providers."""
    
    name: str = ""
    supports_tools: bool = True
    supports_streaming: bool = False
    
    def __init__(self, api_key: str, api_base: Optional[str] = None, **kwargs):
        self.api_key = api_key
        self.api_base = api_base or self._default_base()
        self.extra_headers = kwargs.get("extra_headers", {})
        self.timeout = kwargs.get("timeout", 60)
    
    @abstractmethod
    def _default_base(self) -> str:
        """Get default API base URL."""
        pass
    
    @abstractmethod
    async def chat(
        self,
        messages: List[Dict[str, Any]],
        model: str,
        tools: Optional[List[Dict]] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        """Send chat completion request."""
        pass
    
    def _build_tool_definitions(self, tools: List[Dict]) -> List[Dict]:
        """Build tool definitions for API."""
        return tools


class AnthropicProvider(BaseProvider):
    """Anthropic Claude provider."""
    
    name = "anthropic"
    supports_tools = True
    
    def _default_base(self) -> str:
        return "https://api.anthropic.com"
    
    async def chat(
        self,
        messages: List[Dict[str, Any]],
        model: str,
        tools: Optional[List[Dict]] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        """Call Anthropic API."""
        # Convert messages to Anthropic format
        system = ""
        anthropic_messages = []
        
        for msg in messages:
            if msg["role"] == "system":
                system = msg["content"]
            else:
                anthropic_messages.append({
                    "role": msg["role"],
                    "content": msg["content"]
                })
        
        # Anthropic uses 'user' and 'assistant' only
        # Convert 'tool' role to 'user'
        for msg in anthropic_messages:
            if msg["role"] not in ["user", "assistant"]:
                msg["role"] = "user"
        
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
            **self.extra_headers
        }
        
        body = {
            "model": model,
            "messages": anthropic_messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        
        if system:
            body["system"] = system
        
        if tools:
            body["tools"] = tools
        
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{self.api_base}/v1/messages",
                    headers=headers,
                    json=body,
                    timeout=self.timeout
                )
                resp.raise_for_status()
                data = resp.json()
                
                # Parse response
                content = ""
                tool_calls = []
                
                for block in data.get("content", []):
                    if block["type"] == "text":
                        content += block["text"]
                    elif block["type"] == "tool_use":
                        tool_calls.append(ToolCall(
                            id=block["id"],
                            name=block["name"],
                            arguments=block["input"]
                        ))
                
                return LLMResponse(
                    content=content,
                    tool_calls=tool_calls,
                    input_tokens=data.get("usage", {}).get("input_tokens", 0),
                    output_tokens=data.get("usage", {}).get("output_tokens", 0),
                    model=data.get("model", model),
                    provider=self.name,
                    finish_reason=data.get("stop_reason", "stop")
                )
                
        except httpx.HTTPError as e:
            return LLMResponse(
                content="",
                error=f"HTTP error: {e}",
                provider=self.name
            )
        except Exception as e:
            return LLMResponse(
                content="",
                error=f"Error: {e}",
                provider=self.name
            )


class OpenAIProvider(BaseProvider):
    """OpenAI GPT provider (also works with compatible APIs like DeepSeek)."""
    
    name = "openai"
    supports_tools = True
    
    def _default_base(self) -> str:
        return "https://api.openai.com/v1"
    
    async def chat(
        self,
        messages: List[Dict[str, Any]],
        model: str,
        tools: Optional[List[Dict]] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        """Call OpenAI API."""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            **self.extra_headers
        }
        
        body = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        
        if tools:
            body["tools"] = [{"type": "function", "function": tool} for tool in tools]
            body["tool_choice"] = "auto"
        
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{self.api_base}/chat/completions",
                    headers=headers,
                    json=body,
                    timeout=self.timeout
                )
                resp.raise_for_status()
                data = resp.json()
                
                choice = data["choices"][0]
                message = choice["message"]
                
                # Parse tool calls
                tool_calls = []
                if "tool_calls" in message:
                    for tc in message["tool_calls"]:
                        if tc["type"] == "function":
                            tool_calls.append(ToolCall(
                                id=tc["id"],
                                name=tc["function"]["name"],
                                arguments=json.loads(tc["function"]["arguments"])
                            ))
                
                return LLMResponse(
                    content=message.get("content", ""),
                    tool_calls=tool_calls,
                    input_tokens=data.get("usage", {}).get("prompt_tokens", 0),
                    output_tokens=data.get("usage", {}).get("completion_tokens", 0),
                    model=data.get("model", model),
                    provider=self.name,
                    finish_reason=choice.get("finish_reason", "stop")
                )
                
        except httpx.HTTPError as e:
            return LLMResponse(
                content="",
                error=f"HTTP error: {e}",
                provider=self.name
            )
        except Exception as e:
            return LLMResponse(
                content="",
                error=f"Error: {e}",
                provider=self.name
            )


class DeepSeekProvider(OpenAIProvider):
    """DeepSeek provider (OpenAI-compatible)."""
    
    name = "deepseek"
    
    def _default_base(self) -> str:
        return "https://api.deepseek.com/v1"


class OpenRouterProvider(OpenAIProvider):
    """OpenRouter provider (OpenAI-compatible, multi-model)."""
    
    name = "openrouter"
    
    def _default_base(self) -> str:
        return "https://openrouter.ai/api/v1"
    
    async def chat(self, messages, model, tools=None, temperature=0.7, max_tokens=4096):
        """OpenRouter with extra headers for routing."""
        # Add OpenRouter-specific headers
        if "extra_headers" not in self.__dict__:
            self.extra_headers = {}
        self.extra_headers["HTTP-Referer"] = "https://miniclaw.local"
        self.extra_headers["X-Title"] = "MiniClaw"
        
        return await super().chat(messages, model, tools, temperature, max_tokens)


class SiliconFlowProvider(OpenAIProvider):
    """SiliconFlow provider (Chinese models)."""
    
    name = "siliconflow"
    
    def _default_base(self) -> str:
        return "https://api.siliconflow.cn/v1"


class ProviderManager:
    """Manager for multiple LLM providers."""
    
    # Registry of available providers
    PROVIDERS = {
        "anthropic": AnthropicProvider,
        "openai": OpenAIProvider,
        "deepseek": DeepSeekProvider,
        "openrouter": OpenRouterProvider,
        "siliconflow": SiliconFlowProvider,
    }
    
    def __init__(self):
        self._providers: Dict[str, BaseProvider] = {}
    
    def register_provider(
        self, 
        name: str, 
        api_key: str, 
        api_base: Optional[str] = None,
        **kwargs
    ) -> BaseProvider:
        """Register and configure a provider."""
        if name not in self.PROVIDERS:
            raise ValueError(f"Unknown provider: {name}. Available: {list(self.PROVIDERS.keys())}")
        
        provider_class = self.PROVIDERS[name]
        provider = provider_class(api_key=api_key, api_base=api_base, **kwargs)
        self._providers[name] = provider
        return provider
    
    def get_provider(self, name: str) -> Optional[BaseProvider]:
        """Get a registered provider."""
        return self._providers.get(name)
    
    def get_or_create_provider(self, name: str, **config) -> BaseProvider:
        """Get existing provider or create new one."""
        if name in self._providers:
            return self._providers[name]
        return self.register_provider(name, **config)
    
    def list_providers(self) -> List[str]:
        """List available provider names."""
        return list(self.PROVIDERS.keys())
    
    def list_configured(self) -> List[str]:
        """List configured (registered) providers."""
        return list(self._providers.keys())
    
    @classmethod
    def detect_provider_from_model(cls, model: str) -> Optional[str]:
        """Auto-detect provider from model name."""
        model_lower = model.lower()
        
        # Direct prefix matching
        if model_lower.startswith("claude"):
            return "anthropic"
        elif model_lower.startswith("gpt") or model_lower.startswith("o1"):
            return "openai"
        elif model_lower.startswith("deepseek"):
            return "deepseek"
        elif "/" in model_lower:  # openrouter format: provider/model
            return "openrouter"
        
        return None
    
    async def chat_with_fallback(
        self,
        messages: List[Dict[str, Any]],
        model: str,
        primary_provider: str,
        fallback_providers: List[str] = None,
        tools: Optional[List[Dict]] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        """
        Chat with automatic fallback to backup providers.
        
        Args:
            messages: Conversation messages
            model: Model identifier
            primary_provider: Primary provider to try
            fallback_providers: List of fallback provider names
            tools: Available tools
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
        
        Returns:
            LLMResponse from first successful provider
        """
        providers_to_try = [primary_provider]
        if fallback_providers:
            providers_to_try.extend(fallback_providers)
        
        last_error = None
        
        for provider_name in providers_to_try:
            provider = self._providers.get(provider_name)
            if not provider:
                continue
            
            try:
                response = await provider.chat(
                    messages=messages,
                    model=model,
                    tools=tools,
                    temperature=temperature,
                    max_tokens=max_tokens
                )
                
                if response.error is None:
                    return response
                
                last_error = response.error
                
            except Exception as e:
                last_error = str(e)
                continue
        
        # All providers failed
        return LLMResponse(
            content="",
            error=f"All providers failed. Last error: {last_error}",
            provider="fallback"
        )
