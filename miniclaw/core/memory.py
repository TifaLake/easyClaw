"""
Memory consolidation for long conversations.
Automatically summarizes old messages to save tokens.
"""

import json
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path

from .database import Database, Session


class MemoryConsolidator:
    """
    Simplified memory consolidation.
    
    When conversation exceeds token threshold:
    1. Take oldest unconsolidated messages
    2. Generate summary using LLM
    3. Save to memory.md
    4. Mark messages as consolidated
    """
    
    def __init__(
        self,
        db: Database,
        workspace: Path,
        provider_manager,
        threshold_tokens: int = 30000,
        summary_model: str = "claude-3-5-sonnet-20241022"
    ):
        self.db = db
        self.workspace = workspace
        self.provider = provider_manager
        self.threshold = threshold_tokens
        self.summary_model = summary_model
        
        # Rough estimate: 1 token ≈ 4 characters
        self.chars_per_token = 4
    
    async def maybe_consolidate(self, session: Session) -> bool:
        """
        Check if session needs consolidation and do it.
        
        Returns:
            True if consolidation was performed
        """
        # Get unconsolidated messages
        unconsolidated = self._get_unconsolidated_messages(session)
        if len(unconsolidated) < 10:  # Too few to summarize
            return False
        
        # Estimate tokens
        total_chars = sum(len(m.content) for m in unconsolidated)
        estimated_tokens = total_chars // self.chars_per_token
        
        if estimated_tokens < self.threshold:
            return False
        
        print(f"[Memory] Consolidating {len(unconsolidated)} messages (~{estimated_tokens} tokens)")
        
        # Generate summary
        summary = await self._generate_summary(session, unconsolidated)
        if not summary:
            return False
        
        # Save to memory
        self._save_summary(session, summary)
        
        # Update session
        session.last_consolidated = len(session.messages)
        
        print(f"[Memory] Consolidated to {len(summary)} chars summary")
        return True
    
    def _get_unconsolidated_messages(self, session: Session) -> List[Any]:
        """Get messages that haven't been consolidated yet."""
        # In a real implementation, we'd track this in the database
        # For now, use a simple approach: get all messages
        from .database import Message
        
        # Get recent messages from DB
        recent = self.db.get_recent_messages(
            session.channel,
            session.chat_id,
            limit=100
        )
        
        # Skip if too few
        if len(recent) < 20:
            return recent
        
        # Take first half for consolidation (keep recent context)
        return recent[:len(recent)//2]
    
    async def _generate_summary(
        self,
        session: Session,
        messages: List[Any]
    ) -> Optional[str]:
        """Generate summary of messages using LLM."""
        # Format messages for summary
        conversation = self._format_for_summary(messages)
        
        prompt = f"""Please summarize the following conversation concisely.
Focus on key topics discussed, decisions made, and important information to remember.

Conversation:
{conversation}

Provide a brief summary (2-3 sentences) of what was discussed:"""
        
        try:
            # Use provider to generate summary
            provider = self.provider.get_provider(self.provider.default_provider)
            if not provider:
                return None
            
            response = await provider.chat(
                messages=[
                    {"role": "system", "content": "You are a helpful assistant that summarizes conversations."},
                    {"role": "user", "content": prompt}
                ],
                model=self.summary_model,
                max_tokens=500,
                temperature=0.3  # Lower temp for consistency
            )
            
            if response.error:
                return None
            
            return response.content
            
        except Exception as e:
            print(f"[Memory] Summary generation failed: {e}")
            return None
    
    def _format_for_summary(self, messages: List[Any]) -> str:
        """Format messages for summary generation."""
        lines = []
        for m in messages:
            sender = "User" if not m.is_from_me else "Assistant"
            # Truncate very long messages
            content = m.content[:500] + "..." if len(m.content) > 500 else m.content
            lines.append(f"{sender}: {content}")
        return "\n".join(lines)
    
    def _save_summary(self, session: Session, summary: str) -> None:
        """Save summary to memory file."""
        memory_file = self.workspace / "sessions" / session.id.replace(":", "_") / "memory.md"
        memory_file.parent.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        
        entry = f"""
## Memory Consolidation - {timestamp}

{summary}

---
"""
        
        # Append to file
        with open(memory_file, "a", encoding="utf-8") as f:
            f.write(entry)
    
    def get_memory_context(self, session: Session) -> str:
        """Get consolidated memory as context for LLM."""
        memory_file = self.workspace / "sessions" / session.id.replace(":", "_") / "memory.md"
        
        if not memory_file.exists():
            return ""
        
        try:
            content = memory_file.read_text(encoding="utf-8")
            if len(content) > 10000:
                # Return last 10K chars
                content = "..." + content[-10000:]
            return f"\n<memory>\n{content}\n</memory>\n"
        except:
            return ""


class SimpleMemoryManager:
    """
    Even simpler memory manager without LLM summarization.
    Just keeps recent messages and archives old ones.
    """
    
    def __init__(self, db: Database, max_messages: int = 50):
        self.db = db
        self.max_messages = max_messages
    
    def get_context_messages(
        self,
        channel: str,
        chat_id: str,
        recent_limit: int = 20
    ) -> List[Dict]:
        """
        Get messages for LLM context.
        Returns most recent messages, dropping old ones if too many.
        """
        recent = self.db.get_recent_messages(channel, chat_id, limit=100)
        
        # Keep only recent_limit messages
        if len(recent) > recent_limit:
            recent = recent[-recent_limit:]
        
        return [
            {
                "role": "assistant" if m.is_from_me else "user",
                "content": f"[{m.sender_name}] {m.content}" if not m.is_from_me else m.content
            }
            for m in recent
        ]
