"""Core agent functionality for LLM interactions and code generation.

This module provides the AgentCore class which handles all LLM interactions,
code generation, and API communication with rate limiting and error handling.

Classes:
    AgentCore: Main class for LLM interactions and code generation.

Example:
    Basic usage of the AgentCore:

    ```python
    from agent_core import AgentCore

    agent = AgentCore()
    code = agent.generate_code('Write a hello world function')
    print(code)
    ```
"""

import os
import re
from typing import Any

from dotenv import load_dotenv
from rich.console import Console

from .conversation import ConversationManager
from .logging_config import get_logger, sanitize_for_logging
from .rate_limited_request import RateLimitedRequester

load_dotenv()

logger = get_logger(__name__)
console = Console()


class AgentCore:
    """Core agent for LLM interactions and code generation.

    This class provides the main interface for interacting with Large Language Models
    to generate code. It handles API communication, rate limiting, retries, conversation
    management, and code extraction from LLM responses.

    Attributes:
        model (str): The LLM model identifier being used.
        api_key (str): The API key for authentication.
        min_delay (float): Minimum delay between API requests in seconds.
        max_retries (int): Maximum number of retry attempts for failed requests.
        use_conversation (bool): Whether conversation management is enabled.
        requester (RateLimitedRequester): The HTTP client with rate limiting.
        conversation (ConversationManager | None): The conversation manager instance.

    Example:
        ```python
        # Basic usage with defaults
        agent = AgentCore()
        code = agent.generate_code('Write a sorting function')

        # Advanced configuration
        agent = AgentCore(model='gpt-4-turbo', min_delay=1.0, max_retries=5, max_history=20)
        ```
    """

    def __init__(
        self,
        model: str | None = None,
        api_key: str | None = None,
        min_delay: float = 1.0,
        max_retries: int = 3,
        backoff_factor: float = 2.0,
        max_history: int = 10,
        use_conversation: bool = True,
    ) -> None:
        """Initialize the agent core.

        Sets up the agent with the specified configuration and initializes
        the rate-limited HTTP requester and conversation manager.

        Args:
            model (str | None): LLM model identifier to use. If None, uses MODEL
                environment variable or defaults to 'deepseek/deepseek-chat-v3-0324:free'.
            api_key (str | None): API key for authentication. If None, uses
                OPENROUTER_API_KEY environment variable.
            min_delay (float): Minimum delay between API requests in seconds.
            max_retries (int): Maximum number of retry attempts for failed requests.
            backoff_factor (float): Exponential backoff multiplier for retry delays.
            max_history (int): Maximum number of conversation messages to maintain.
            use_conversation (bool): Whether to enable conversation management features.

        Raises:
            ValueError: If no API key is provided via parameter or environment variable.

        Example:
            ```python
            # Use environment variables
            agent = AgentCore()

            # Override specific settings
            agent = AgentCore(model='gpt-4-turbo', min_delay=1.0, max_retries=5, use_conversation=False)
            ```
        """
        self.model = model or os.getenv('MODEL', 'deepseek/deepseek-chat-v3-0324:free')
        self.api_key = api_key or os.getenv('OPENROUTER_API_KEY')
        self.min_delay = min_delay
        self.max_retries = max_retries
        self.use_conversation = use_conversation

        if not self.api_key:
            raise ValueError('OPENROUTER_API_KEY environment variable is required')

        # Initialize rate-limited requester
        self.requester = RateLimitedRequester(min_delay=min_delay, max_retries=max_retries, backoff_factor=backoff_factor)

        # Initialize conversation manager
        self.conversation: ConversationManager | None
        if use_conversation:
            self.conversation = ConversationManager(max_history=max_history)
        else:
            self.conversation = None

        logger.info(f'Initialized AgentCore with model: {self.model}, conversation: {use_conversation}')

    def generate_code(self, prompt: str, save_to_context: bool = False) -> str:
        """Generate code from a prompt using the configured LLM.

        Sends the prompt to the LLM API, handles conversation context if enabled,
        and extracts code from the response. Optionally saves the interaction
        to persistent context for future reference.

        Args:
            prompt (str): The coding prompt or instruction to send to the LLM.
            save_to_context (bool): Whether to save this interaction to persistent
                context for future sessions. Defaults to False.

        Returns:
            str: The generated code extracted from the LLM response.

        Raises:
            Exception: If the API request fails, the response is invalid, or
                code extraction fails.

        Example:
            ```python
            agent = AgentCore()

            # Basic code generation
            code = agent.generate_code('Write a function to sort a list')

            # Save important interactions to context
            code = agent.generate_code('Write a web scraper for news sites', save_to_context=True)
            ```
        """
        logger.debug(f'Generating code for prompt: {prompt[:100]}...')

        try:
            # Prepare messages for API
            messages = self._prepare_messages(prompt)

            # Make API request and get response
            response = self._make_api_request(messages)

            # Process the response and extract content
            content = self._process_api_response(response)

            # Add assistant response to conversation
            self._update_conversation(content)

            # Extract code from response
            code = self._extract_code(content)

            # Save to context if requested
            self._save_to_context_if_requested(prompt, code, save_to_context)

            logger.info('Code generation successful')
            return code

        except Exception as e:
            logger.error(f'Code generation failed: {e}')
            self._handle_api_error(e)
            raise  # Re-raise to satisfy return type

    def _prepare_messages(self, prompt: str) -> list[dict[str, str]]:
        """Prepare messages for API request based on conversation state."""
        if self.conversation:
            self.conversation.add_user_message(prompt)
            return self.conversation.get_messages_for_api()
        else:
            return [{'role': 'user', 'content': prompt}]

    def _make_api_request(self, messages: list[dict[str, str]]) -> dict[str, Any]:
        """Make the API request to OpenRouter."""
        url = 'https://openrouter.ai/api/v1/chat/completions'
        headers = {
            'Authorization': f'Bearer {self.api_key}',
            'HTTP-Referer': 'https://brent-wilkins.com',
            'X-Title': 'AI Coding Agent',
            'Content-Type': 'application/json',
        }
        data = {'model': self.model, 'messages': messages}

        response = self.requester.post(url, json=data, headers=headers)
        logger.debug(f'OpenRouter API response: {sanitize_for_logging(response)}')
        return response

    def _process_api_response(self, response: dict[str, Any]) -> str:
        """Process API response and handle errors."""
        # Check for error response first
        if 'error' in response:
            self._handle_error_response(response['error'])

        # Extract response content from successful response
        if 'choices' not in response or not response['choices']:
            logger.error('Response missing choices array')
            raise ValueError('Invalid response format from OpenRouter API: missing choices')

        try:
            content = response['choices'][0]['message']['content']
            logger.debug(f'Content from API response: {content[:50]}')
            return str(content)  # Ensure we return a string
        except KeyError as e:
            logger.error(f'Response parsing failed - missing key: {e}')
            raise ValueError(f'Invalid response format from OpenRouter API: missing {e}') from e

    def _handle_error_response(self, error_info: dict[str, Any]) -> None:
        """Handle error responses from the API."""
        error_message = error_info.get('message', 'Unknown error')
        error_code = error_info.get('code', 'Unknown code')
        provider_name = error_info.get('metadata', {}).get('provider_name', 'Unknown provider')

        # Classify error types for better handling
        if error_code == 524:
            # Cloudflare timeout - backend provider didn't respond in time
            logger.warning(f'Backend timeout from {provider_name}: {error_message} (code: {error_code})')
            raise TimeoutError(f'Backend provider {provider_name} timed out: {error_message}')
        elif error_code in [502, 503, 504]:
            # Other server errors that might be retryable
            logger.warning(f'Server error from {provider_name}: {error_message} (code: {error_code})')
            raise ConnectionError(f'Server error from {provider_name}: {error_message} (code: {error_code})')
        else:
            # Client errors or other non-retryable errors
            logger.error(f'OpenRouter API error: {error_message} (code: {error_code}, provider: {provider_name})')
            raise ValueError(f'OpenRouter API error: {error_message} (code: {error_code}, provider: {provider_name})')

    def _update_conversation(self, content: str) -> None:
        """Update conversation with assistant response."""
        if self.conversation:
            self.conversation.add_assistant_message(content)

    def _save_to_context_if_requested(self, prompt: str, code: str, save_to_context: bool) -> None:
        """Save interaction to context if requested."""
        if save_to_context and self.conversation:
            context_key = f'Code_{len(self.conversation.messages) // 2}'
            context_content = f'**Prompt:** {prompt}\n\n**Generated Code:**\n```python\n{code}\n```'
            self.conversation.save_to_context(context_key, context_content, self.model)

    def _handle_api_error(self, error: Exception) -> None:
        """Handle and re-raise API errors with better context."""
        error_msg = str(error).lower()
        if 'unauthorized' in error_msg or '401' in error_msg:
            raise ValueError('Invalid API key. Please check your OPENROUTER_API_KEY.') from error
        elif 'quota' in error_msg or 'credits' in error_msg:
            raise ValueError('Insufficient credits or quota exceeded. Please check your OpenRouter account.') from error
        elif 'model' in error_msg and 'not found' in error_msg:
            raise ValueError(f"Model '{self.model}' not available. Please check the model name.") from error
        else:
            raise error

    def test_connection(self) -> bool:
        """Test the API connection by sending a simple request.

        Sends a basic "Hello, World!" code generation request to verify that
        the API key is valid and the service is accessible.

        Returns:
            bool: True if the connection test succeeds, False otherwise.

        Example:
            ```python
            agent = AgentCore()
            if agent.test_connection():
                print('API connection successful!')
            else:
                print('API connection failed')
            ```
        """
        try:
            test_prompt = "print('Hello, World!')"
            result = self.generate_code(f'Write this exact code: {test_prompt}')
            return 'Hello' in result or 'print' in result
        except Exception as e:
            logger.error(f'Connection test failed: {e}')
            return False

    def _extract_code(self, text: str) -> str:
        """Extract Python code from LLM response.

        Simple approach: Only look for Python code blocks. If none found,
        look for generic code blocks that might be Python. Otherwise fail.

        Args:
            text (str): Raw LLM response text

        Returns:
            str: Extracted Python code, or original text if no Python found
        """
        # 1. Look for explicit Python code blocks
        python_pattern = r'```python\s*\n(.*?)```'
        python_matches = list(re.finditer(python_pattern, text, re.DOTALL | re.IGNORECASE))

        if python_matches:
            code = python_matches[0].group(1).strip()
            logger.debug('Found Python code block')
            return code

        # 2. Look for generic code blocks that might be Python
        generic_pattern = r'```\s*\n(.*?)```'
        generic_matches = list(re.finditer(generic_pattern, text, re.DOTALL | re.IGNORECASE))

        for match in generic_matches:
            code = match.group(1).strip()
            # Simple check: if it looks like Python, use it
            if self._looks_like_python(code):
                logger.debug('Found generic code block that looks like Python')
                return code

        # 3. No Python code found - raise an error
        logger.warning('No Python code found in response')
        raise ValueError('No Python code found in the response. The LLM may have returned content in a different language or format.')

    def _looks_like_python(self, content: str) -> bool:
        """Simple check if content looks like Python code.

        Args:
            content (str): The content to analyze

        Returns:
            bool: True if content appears to be Python code
        """
        content = content.strip()

        # Empty content is not Python
        if not content:
            return False

        # Skip file structures and documentation
        if any(pattern in content for pattern in ['├──', '└──', '│', 'my-website/']):
            return False

        # Look for Python-specific patterns
        python_patterns = [
            r'def\s+\w+\s*\(',  # Function definitions
            r'class\s+\w+',  # Class definitions
            r'import\s+\w+',  # Import statements
            r'from\s+\w+\s+import',  # From imports
            r'if\s+.*:',  # If statements
            r'for\s+.*:',  # For loops
            r'while\s+.*:',  # While loops
            r'print\s*\(',  # Print statements
            r'return\s+',  # Return statements
            r'#.*',  # Python comments
        ]

        # If it contains Python patterns, it's probably Python
        return any(re.search(pattern, content, re.IGNORECASE) for pattern in python_patterns)

    def update_model(self, model: str) -> None:
        """Update the LLM model being used for code generation.

        Changes the model identifier for future API requests. This allows
        switching between different models without recreating the agent.

        Args:
            model (str): New LLM model identifier (e.g., "gpt-4", "claude-3").

        Example:
            ```python
            agent = AgentCore()
            agent.update_model('gpt-4-turbo')
            code = agent.generate_code('Write a function')  # Uses new model
            ```
        """
        self.model = model
        logger.info(f'Updated model to: {model}')

    def save_to_context(self, key: str, content: str) -> None:
        """Save important information to persistent context.

        Stores key-value pairs in the conversation's persistent context,
        which will be available across sessions and can be referenced
        in future conversations.

        Args:
            key (str): Unique identifier for the context entry.
            content (str): The content to save (can include markdown formatting).

        Note:
            This method requires conversation management to be enabled.
            If disabled, a warning will be logged and no action taken.

        Example:
            ```python
            agent = AgentCore()
            agent.save_to_context('project_requirements', 'Build a REST API with FastAPI and PostgreSQL')
            ```
        """
        if self.conversation:
            self.conversation.save_to_context(key, content, self.model)
        else:
            logger.warning('Cannot save to context: conversation management disabled')

    def clear_conversation(self) -> None:
        """Clear the current conversation history.

        Removes all messages from the current conversation while preserving
        persistent context. This is useful for starting a fresh conversation
        while keeping important saved information.

        Note:
            This method requires conversation management to be enabled.
            If disabled, a warning will be logged and no action taken.

        Example:
            ```python
            agent = AgentCore()
            # ... have a conversation ...
            agent.clear_conversation()  # Start fresh
            ```
        """
        if self.conversation:
            self.conversation.clear_conversation()
        else:
            logger.warning('Cannot clear conversation: conversation management disabled')

    def get_conversation_summary(self) -> str:
        """Get a summary of the current conversation.

        Returns a formatted summary including message count, recent topics,
        and other conversation statistics.

        Returns:
            str: Formatted conversation summary or a message indicating
                conversation management is disabled.

        Example:
            ```python
            agent = AgentCore()
            # ... have a conversation ...
            summary = agent.get_conversation_summary()
            print(summary)
            ```
        """
        if self.conversation:
            return self.conversation.get_conversation_summary()
        else:
            return 'Conversation management disabled'

    def export_conversation(self, filename: str | None = None) -> str | None:
        """Export conversation to a JSON file.

        Saves the current conversation history and context to a JSON file
        that can be loaded later to resume the conversation.

        Args:
            filename (str | None): Optional filename for the export. If None,
                a timestamp-based filename will be generated automatically.

        Returns:
            str | None: Path to the exported file, or None if conversation
                management is disabled.

        Example:
            ```python
            agent = AgentCore()
            # ... have a conversation ...

            # Auto-generated filename
            path = agent.export_conversation()

            # Custom filename
            path = agent.export_conversation('my_session.json')
            ```
        """
        if self.conversation:
            export_path = self.conversation.export_conversation(filename)
            return str(export_path)
        else:
            logger.warning('Cannot export conversation: conversation management disabled')
            return None

    def get_stats(self) -> dict[str, Any]:
        """Get comprehensive statistics about the agent's usage.

        Returns detailed statistics including API usage, conversation metrics,
        and configuration information.

        Returns:
            dict: Dictionary containing statistics with keys:
                - model: Current LLM model being used
                - min_delay: Minimum delay between requests
                - max_retries: Maximum retry attempts
                - total_requests: Total API requests made
                - failed_requests: Number of failed requests
                - conversation_enabled: Whether conversation management is active
                - Additional conversation stats if enabled

        Example:
            ```python
            agent = AgentCore()
            stats = agent.get_stats()
            print(f'Total requests: {stats["total_requests"]}')
            print(f'Model: {stats["model"]}')
            ```
        """
        stats = {
            'model': self.model,
            'min_delay': self.min_delay,
            'max_retries': self.max_retries,
            'total_requests': getattr(self.requester, '_request_count', 0),
            'failed_requests': getattr(self.requester, '_failed_count', 0),
            'conversation_enabled': self.use_conversation,
        }

        if self.conversation:
            stats.update(self.conversation.get_stats())

        return stats
