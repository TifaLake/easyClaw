#!/usr/bin/env python3
"""
Agent runner - runs inside Docker container.
Receives input via stdin, outputs via stdout.
Supports multiple LLM providers.
"""

import base64
import json
import os
import sys
from pathlib import Path
from typing import Dict, Any, List

# Provider imports (with fallbacks)
try:
    import anthropic
except ImportError:
    anthropic = None

try:
    import openai
except ImportError:
    openai = None


class ToolRegistry:
    """Simple tool registry for container agent."""
    
    def __init__(self, workspace: Path):
        self.workspace = workspace
    
    def list_tools(self) -> List[Dict]:
        """List available tools."""
        return [
            {
                "name": "read_file",
                "description": "Read a file from the workspace",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Relative path to file"}
                    },
                    "required": ["path"]
                }
            },
            {
                "name": "write_file",
                "description": "Write content to a file",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Relative path to file"},
                        "content": {"type": "string", "description": "Content to write"}
                    },
                    "required": ["path", "content"]
                }
            },
            {
                "name": "list_dir",
                "description": "List files in a directory",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Relative path to directory (default: root)"}
                    }
                }
            },
            {
                "name": "web_search",
                "description": "Search the web using DuckDuckGo",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Search query"}
                    },
                    "required": ["query"]
                }
            },
        ]
    
    def execute(self, name: str, arguments: Dict) -> str:
        """Execute a tool."""
        try:
            if name == "read_file":
                return self._read_file(arguments.get("path", ""))
            elif name == "write_file":
                return self._write_file(arguments.get("path", ""), arguments.get("content", ""))
            elif name == "list_dir":
                return self._list_dir(arguments.get("path", "."))
            elif name == "web_search":
                return self._web_search(arguments.get("query", ""))
            else:
                return f"Error: Unknown tool '{name}'"
        except Exception as e:
            return f"Error executing {name}: {e}"
    
    def _read_file(self, path: str) -> str:
        """Read file from workspace."""
        target = self._resolve_path(path)
        if not target.exists():
            return f"Error: File not found: {path}"
        if target.is_dir():
            return f"Error: Path is a directory: {path}"
        return target.read_text(encoding='utf-8')
    
    def _write_file(self, path: str, content: str) -> str:
        """Write file to workspace."""
        target = self._resolve_path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding='utf-8')
        return f"File written successfully: {path}"
    
    def _list_dir(self, path: str) -> str:
        """List directory contents."""
        target = self._resolve_path(path)
        if not target.exists():
            return f"Error: Directory not found: {path}"
        if not target.is_dir():
            return f"Error: Path is not a directory: {path}"
        
        items = []
        for item in target.iterdir():
            prefix = "📁 " if item.is_dir() else "📄 "
            items.append(f"{prefix}{item.name}")
        return "\n".join(items) if items else "(empty directory)"
    
    def _web_search(self, query: str) -> str:
        """Simple web search using DuckDuckGo."""
        try:
            import urllib.request
            import urllib.parse
            
            encoded = urllib.parse.quote(query)
            url = f"https://html.duckduckgo.com/html/?q={encoded}"
            
            req = urllib.request.Request(
                url,
                headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.0'
                }
            )
            
            with urllib.request.urlopen(req, timeout=15) as resp:
                html = resp.read().decode('utf-8', errors='ignore')
                
                # Simple parsing - extract result titles
                import re
                results = []
                # Look for result titles
                matches = re.findall(r'class="result__a"[^>]*>([^<]+)', html)
                for i, title in enumerate(matches[:5], 1):
                    # Clean up HTML entities
                    title = title.replace('&quot;', '"').replace('&amp;', '&')
                    results.append(f"{i}. {title}")
                
                if results:
                    return "Search results:\n" + "\n".join(results)
                return "No results found or search blocked."
                
        except Exception as e:
            return f"Search error: {e}"
    
    def _resolve_path(self, path: str) -> Path:
        """Resolve and validate path is within workspace."""
        # Normalize path
        target = (self.workspace / path).resolve()
        
        # Security check: must be within workspace
        workspace_resolved = self.workspace.resolve()
        if not str(target).startswith(str(workspace_resolved)):
            raise ValueError(f"Path outside workspace: {path}")
        
        return target


class ContainerAgent:
    """Agent that runs inside container."""
    
    def __init__(self):
        self.workspace = Path("/workspace")
        self.tools = ToolRegistry(self.workspace)
        
        # Load config from env
        self.provider = os.getenv("PROVIDER", "anthropic")
        self.model = os.getenv("MODEL", "claude-3-5-sonnet-20241022")
        self.api_key = os.getenv("API_KEY", "")
        self.api_base = os.getenv("API_BASE", "")
        self.temperature = float(os.getenv("TEMPERATURE", "0.7"))
        self.max_tokens = int(os.getenv("MAX_TOKENS", "4096"))
        
        # Parse extra headers
        extra_headers_json = os.getenv("EXTRA_HEADERS", "{}")
        try:
            self.extra_headers = json.loads(extra_headers_json)
        except:
            self.extra_headers = {}
        
        # Media files to process
        self.media_files = []
        self.transcribed_audio = None
    
    def run(self, input_data: Dict) -> Dict:
        """Process input and return response."""
        try:
            prompt = input_data.get("prompt", "")
            context = input_data.get("context", [])
            
            # Process media files if provided
            self.media_files = input_data.get("media_files", [])
            if self.media_files:
                media_info = self._process_media_files()
                if media_info:
                    prompt = f"{media_info}\n\n{prompt}" if prompt else media_info
            
            # Load memory
            memory = self._load_memory()
            
            # Build system prompt
            system_prompt = self._build_system_prompt(memory)
            
            # Build messages
            messages = self._build_messages(context, prompt, system_prompt)
            
            # Call appropriate provider
            if self.provider == "anthropic":
                return self._call_anthropic(messages)
            else:
                return self._call_openai_compatible(messages)
                
        except Exception as e:
            import traceback
            return {
                "status": "error",
                "response": "",
                "error": f"Agent error: {e}\n{traceback.format_exc()}",
                "tokens": {}
            }
    
    def _process_media_files(self) -> str:
        """Process media files and return description for prompt."""
        if not self.media_files:
            return ""
        
        media_parts = []
        
        for media in self.media_files:
            media_type = media.get("type", "file")
            media_path = media.get("path", "")
            
            if not media_path:
                continue
            
            full_path = self.workspace / Path(media_path).name
            
            if media_type == "image":
                # For images, we'll include base64 data if using vision models
                # For now, note that image was received
                media_parts.append(f"[Image received: {Path(media_path).name}]")
                
                # Try to encode image for vision models
                try:
                    if full_path.exists():
                        import base64
                        with open(full_path, 'rb') as f:
                            image_data = base64.b64encode(f.read()).decode('utf-8')
                        # Store for vision model use
                        media['_base64'] = image_data
                except Exception as e:
                    print(f"Failed to encode image: {e}", file=sys.stderr)
                    
            elif media_type == "audio":
                # Transcribe audio using OpenAI Whisper
                transcription = self._transcribe_audio(full_path)
                if transcription:
                    media_parts.append(f"[Audio transcription: {transcription}]")
                    self.transcribed_audio = transcription
                else:
                    media_parts.append("[Audio file received but could not be transcribed]")
            else:
                media_parts.append(f"[File received: {Path(media_path).name}]")
        
        return "\n".join(media_parts) if media_parts else ""
    
    def _transcribe_audio(self, audio_path: Path) -> str:
        """Transcribe audio file using OpenAI Whisper API."""
        if not audio_path.exists():
            return ""
        
        try:
            if not openai:
                return ""
            
            # Use OpenAI Whisper for transcription
            client = openai.OpenAI(api_key=self.api_key)
            
            # Check if we need to convert mp3 to supported format
            # Whisper supports mp3, mp4, mpeg, mpga, m4a, wav, webm
            
            with open(audio_path, 'rb') as audio_file:
                response = client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio_file,
                    language="zh" if self._is_chinese_context() else "en"
                )
            
            return response.text
            
        except Exception as e:
            print(f"Transcription error: {e}", file=sys.stderr)
            return ""
    
    def _is_chinese_context(self) -> bool:
        """Check if current context is Chinese."""
        # Simple heuristic - can be improved
        return True  # Default to Chinese for WeChat
    
    def _load_memory(self) -> str:
        """Load memory file."""
        memory_file = self.workspace / "memory.md"
        if memory_file.exists():
            return memory_file.read_text()
        return ""
    
    def _build_system_prompt(self, memory: str) -> str:
        """Build system prompt with memory."""
        return f"""You are MiniClaw, a helpful AI assistant.

<memory>
{memory}
</memory>

You have access to tools for file operations and web search. Use them when needed.
Always respond in the same language as the user's message.
Be concise but thorough.
"""
    
    def _build_messages(self, context: List[Dict], prompt: str, system: str) -> List[Dict]:
        """Build message list for API."""
        messages = []
        
        # Add system message (for OpenAI-style APIs)
        if self.provider != "anthropic":
            messages.append({"role": "system", "content": system})
        
        # Add context messages
        for ctx in context:
            role = ctx.get("role", "user")
            content = ctx.get("content", "")
            
            # Skip empty
            if not content:
                continue
            
            # Map roles
            if role not in ["user", "assistant", "system"]:
                role = "user"
            
            messages.append({"role": role, "content": content})
        
        # Add current prompt with media support
        content = self._build_content_with_media(prompt)
        messages.append({"role": "user", "content": content})
        
        return messages
    
    def _build_content_with_media(self, prompt: str):
        """Build content with media support for vision models."""
        # Check if we have images with base64 data
        images = [m for m in self.media_files if m.get("type") == "image" and m.get("_base64")]
        
        if not images:
            return prompt
        
        # Build multimodal content
        content = []
        
        if prompt:
            content.append({"type": "text", "text": prompt})
        
        for img in images:
            content.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/jpeg;base64,{img['_base64']}"
                }
            })
        
        return content
    
    def _call_anthropic(self, messages: List[Dict]) -> Dict:
        """Call Anthropic API."""
        if not anthropic:
            return {"status": "error", "response": "", "error": "anthropic package not installed"}
        
        client = anthropic.Anthropic(api_key=self.api_key)
        
        # Separate system from messages
        system = ""
        if messages and messages[0]["role"] == "system":
            system = messages[0]["content"]
            messages = messages[1:]
        
        # Convert messages to Anthropic format
        anthropic_messages = []
        for m in messages:
            role = m["role"]
            content = m["content"]
            
            # Handle multimodal content
            if isinstance(content, list):
                anthropic_content = []
                for item in content:
                    if item.get("type") == "text":
                        anthropic_content.append({
                            "type": "text",
                            "text": item["text"]
                        })
                    elif item.get("type") == "image_url":
                        # Convert to Anthropic image format
                        image_url = item["image_url"]["url"]
                        if image_url.startswith("data:image"):
                            # Extract base64 data
                            import base64
                            base64_data = image_url.split(",")[1]
                            media_type = image_url.split(";")[0].split(":")[1]
                            anthropic_content.append({
                                "type": "image",
                                "source": {
                                    "type": "base64",
                                    "media_type": media_type,
                                    "data": base64_data
                                }
                            })
                anthropic_messages.append({"role": role, "content": anthropic_content})
            else:
                anthropic_messages.append({"role": role, "content": content})
        
        messages = anthropic_messages
        
        # Ensure alternating user/assistant
        filtered = []
        last_role = None
        for m in messages:
            if m["role"] != last_role:
                filtered.append(m)
                last_role = m["role"]
        messages = filtered
        
        # Call API
        response = client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            system=system,
            messages=messages,
            tools=self.tools.list_tools()
        )
        
        # Handle tool calls
        while response.stop_reason == "tool_use":
            tool_results = []
            text_content = ""
            
            for block in response.content:
                if block.type == "text":
                    text_content += block.text
                elif block.type == "tool_use":
                    # Execute tool
                    result = self.tools.execute(block.name, block.input)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result
                    })
            
            # Continue conversation
            messages.append({
                "role": "assistant",
                "content": [b.model_dump() for b in response.content]
            })
            messages.append({
                "role": "user",
                "content": tool_results
            })
            
            response = client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                system=system,
                messages=messages,
                tools=self.tools.list_tools()
            )
        
        # Extract final text
        content = ""
        for block in response.content:
            if block.type == "text":
                content += block.text
        
        return {
            "status": "success",
            "response": content,
            "error": "",
            "tokens": {
                "input": response.usage.input_tokens,
                "output": response.usage.output_tokens
            }
        }
    
    def _call_openai_compatible(self, messages: List[Dict]) -> Dict:
        """Call OpenAI-compatible API."""
        if not openai:
            return {"status": "error", "response": "", "error": "openai package not installed"}
        
        # Build client
        client_kwargs = {"api_key": self.api_key}
        if self.api_base:
            client_kwargs["base_url"] = self.api_base
        
        client = openai.OpenAI(**client_kwargs)
        
        # Convert tools to OpenAI format
        tools = [{"type": "function", "function": t} for t in self.tools.list_tools()]
        
        # Call API
        response = client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            tools=tools,
            tool_choice="auto"
        )
        
        message = response.choices[0].message
        
        # Handle tool calls
        while message.tool_calls:
            # Add assistant message
            messages.append({
                "role": "assistant",
                "content": message.content or "",
                "tool_calls": [tc.model_dump() for tc in message.tool_calls]
            })
            
            # Execute tools
            for tc in message.tool_calls:
                if tc.type == "function":
                    result = self.tools.execute(
                        tc.function.name,
                        json.loads(tc.function.arguments)
                    )
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": result
                    })
            
            # Continue
            response = client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                tools=tools,
                tool_choice="auto"
            )
            message = response.choices[0].message
        
        return {
            "status": "success",
            "response": message.content or "",
            "error": "",
            "tokens": {
                "input": response.usage.prompt_tokens if response.usage else 0,
                "output": response.usage.completion_tokens if response.usage else 0
            }
        }


def main():
    """Main entry point."""
    # Read input from stdin
    input_text = sys.stdin.read()
    
    try:
        input_data = json.loads(input_text)
    except json.JSONDecodeError as e:
        print(json.dumps({
            "status": "error",
            "response": "",
            "error": f"Invalid JSON input: {e}",
            "tokens": {}
        }))
        return
    
    # Run agent
    agent = ContainerAgent()
    result = agent.run(input_data)
    
    # Output result
    print(json.dumps(result))


if __name__ == "__main__":
    main()
