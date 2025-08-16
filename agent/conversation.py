"""Conversation management for maintaining context across interactions."""

from datetime import datetime
import json
from pathlib import Path
from typing import Any

from rich.console import Console

from .logging_config import get_logger

logger = get_logger(__name__)
console = Console()


class ConversationManager:
    """Manages conversation history and context for the AI agent."""

    def __init__(self, max_history: int = 10, context_dir: Path = Path('./context'), auto_save: bool = True):
        """Initialize conversation manager.

        Args:
            max_history: Maximum number of conversation turns to keep
            context_dir: Directory for storing context files
            auto_save: Whether to auto-save conversations
        """
        self.max_history = max_history
        self.context_dir = Path(context_dir)
        self.auto_save = auto_save

        # Ensure context directory exists
        self.context_dir.mkdir(exist_ok=True)

        # Conversation state
        self.messages: list[dict[str, str]] = []
        self.system_prompt: str | None = None
        self.saved_context: dict[str, str] = {}

        # Load system prompt and saved context
        self._load_system_prompt()
        self._load_saved_context()

        logger.info(f'Initialized ConversationManager with max_history={max_history}')

    def set_system_prompt(self, prompt: str) -> None:
        """Set the system prompt.

        Args:
            prompt: System prompt text
        """
        self.system_prompt = prompt
        logger.debug('System prompt updated')

    def add_user_message(self, content: str) -> None:
        """Add a user message to the conversation.

        Args:
            content: User message content
        """
        self.messages.append({'role': 'user', 'content': content, 'timestamp': datetime.now().isoformat()})
        self._trim_history()
        logger.debug(f'Added user message: {content[:50]}...')

    def add_assistant_message(self, content: str) -> None:
        """Add an assistant message to the conversation.

        Args:
            content: Assistant message content
        """
        self.messages.append({'role': 'assistant', 'content': content, 'timestamp': datetime.now().isoformat()})
        self._trim_history()
        logger.debug(f'Added assistant message: {content[:50]}...')

        if self.auto_save:
            self._auto_save_conversation()

    def get_messages_for_api(self) -> list[dict[str, str]]:
        """Get messages formatted for API calls.

        Returns:
            List of messages with system prompt included
        """
        api_messages = []

        # Add system prompt if available
        if self.system_prompt:
            api_messages.append({'role': 'system', 'content': self._build_system_content()})

        # Add conversation history (without timestamps for API)
        for msg in self.messages:
            api_messages.append({'role': msg['role'], 'content': msg['content']})

        return api_messages

    def save_to_context(self, key: str, content: str, model_name: str | None = None) -> None:
        """Save important information to persistent context.

        Args:
            key: Context key/identifier
            content: Content to save
            model_name: Optional model name for model-specific context
        """
        context_file = self.context_dir / f'{model_name.replace("/", "_")}.md' if model_name else self.context_dir / 'general.md'

        # Load existing context
        existing_content = ''
        if context_file.exists():
            existing_content = context_file.read_text()

        # Add new content with timestamp
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M')
        new_entry = f'\n\n## {key} ({timestamp})\n\n{content}\n'

        # Write updated content
        context_file.write_text(existing_content + new_entry)

        # Update in-memory cache
        self.saved_context[key] = content

        console.print(f'[green]💾 Saved to context: {key}[/green]')
        logger.info(f'Saved context: {key} to {context_file}')

    def clear_conversation(self) -> None:
        """Clear the current conversation history."""
        self.messages.clear()
        logger.info('Conversation history cleared')

    def get_conversation_summary(self) -> str:
        """Get a summary of the current conversation.

        Returns:
            Formatted conversation summary
        """
        if not self.messages:
            return 'No conversation history'

        summary = f'Conversation ({len(self.messages)} messages):\n'
        for i, msg in enumerate(self.messages[-5:], 1):  # Show last 5
            role = msg['role'].title()
            content = msg['content'][:100] + '...' if len(msg['content']) > 100 else msg['content']
            summary += f'{i}. {role}: {content}\n'

        return summary

    def export_conversation(self, filename: str | None = None) -> Path:
        """Export conversation to a file.

        Args:
            filename: Optional filename, defaults to timestamp

        Returns:
            Path to exported file
        """
        if not filename:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f'conversation_{timestamp}.json'

        export_path = self.context_dir / filename

        export_data = {
            'timestamp': datetime.now().isoformat(),
            'system_prompt': self.system_prompt,
            'messages': self.messages,
            'saved_context': self.saved_context,
        }

        export_path.write_text(json.dumps(export_data, indent=2))
        console.print(f'[green]📁 Exported conversation to {export_path}[/green]')
        return export_path

    def load_conversation(self, filepath: Path) -> None:
        """Load conversation from a file.

        Args:
            filepath: Path to conversation file
        """
        try:
            data = json.loads(filepath.read_text())
            self.system_prompt = data.get('system_prompt')
            self.messages = data.get('messages', [])
            self.saved_context = data.get('saved_context', {})

            console.print(f'[green]📂 Loaded conversation from {filepath}[/green]')
            logger.info(f'Loaded conversation with {len(self.messages)} messages')
        except Exception as e:
            logger.error(f'Failed to load conversation: {e}')
            raise

    def _load_system_prompt(self) -> None:
        """Load system prompt from file if it exists."""
        system_file = self.context_dir / 'system_prompt.md'
        if system_file.exists():
            self.system_prompt = system_file.read_text().strip()
            logger.debug('Loaded system prompt from file')
        else:
            # Create default system prompt
            default_prompt = """You are an expert AI coding assistant. You help users write, debug, and improve Python code.

Key guidelines:
- Write clean, readable, and well-documented code
- Explain your reasoning when helpful
- Ask clarifying questions if the request is ambiguous
- Suggest best practices and optimizations
- Test your code when possible

When generating code:
- Include proper error handling
- Add helpful comments
- Follow language-specific conventions
- Consider edge cases"""

            system_file.write_text(default_prompt)
            self.system_prompt = default_prompt
            logger.info('Created default system prompt')

    def _load_saved_context(self) -> None:
        """Load saved context from context files."""
        for context_file in self.context_dir.glob('*.md'):
            if context_file.name != 'system_prompt.md':
                content = context_file.read_text()
                self.saved_context[context_file.stem] = content

        if self.saved_context:
            logger.debug(f'Loaded {len(self.saved_context)} context files')

    def _build_system_content(self) -> str:
        """Build the complete system prompt including saved context.

        Returns:
            Complete system prompt with context
        """
        content = self.system_prompt or ''

        # Add saved context if available
        if self.saved_context:
            content += '\n\n## Saved Context\n\nThe following information has been marked as important to remember:\n'
            for key, value in self.saved_context.items():
                content += f'\n### {key}\n{value}\n'

        return content

    def _trim_history(self) -> None:
        """Trim conversation history to max_history length."""
        if len(self.messages) > self.max_history:
            # Keep the most recent messages
            self.messages = self.messages[-self.max_history :]
            logger.debug(f'Trimmed conversation history to {self.max_history} messages')

    def _auto_save_conversation(self) -> None:
        """Auto-save conversation periodically."""
        # Save every 5 messages
        if len(self.messages) % 5 == 0:
            try:
                self.export_conversation('auto_save.json')
            except Exception as e:
                logger.warning(f'Auto-save failed: {e}')

    def get_stats(self) -> dict[str, Any]:
        """Get conversation statistics.

        Returns:
            Dictionary with conversation stats
        """
        return {
            'total_messages': len(self.messages),
            'max_history': self.max_history,
            'has_system_prompt': bool(self.system_prompt),
            'saved_context_items': len(self.saved_context),
            'context_files': len(list(self.context_dir.glob('*.md'))),
            'auto_save': self.auto_save,
        }
