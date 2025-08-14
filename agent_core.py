"""
Core agent functionality for LLM interactions and code generation.
"""
import logging
import os
import re
from typing import Optional

from dotenv import load_dotenv
from rich.console import Console

from rate_limited_request import RateLimitedRequester

load_dotenv()

logger = logging.getLogger(__name__)
console = Console()


class AgentCore:
    """Core agent for LLM interactions and code generation."""
    
    def __init__(
        self,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        min_delay: float = 3.0,
        max_retries: int = 3,
        backoff_factor: float = 2.0
    ):
        """Initialize the agent core.
        
        Args:
            model: LLM model to use (defaults to env var or deepseek)
            api_key: API key (defaults to env var)
            min_delay: Minimum delay between requests
            max_retries: Maximum retry attempts
            backoff_factor: Exponential backoff factor
        """
        self.model = model or os.getenv('MODEL', 'deepseek/deepseek-chat-v3-0324:free')
        self.api_key = api_key or os.getenv('OPENROUTER_API_KEY')
        self.min_delay = min_delay
        self.max_retries = max_retries
        
        if not self.api_key:
            raise ValueError("OPENROUTER_API_KEY environment variable is required")
        
        # Initialize rate-limited requester
        self.requester = RateLimitedRequester(
            min_delay=min_delay,
            max_retries=max_retries,
            backoff_factor=backoff_factor
        )
        
        logger.info(f"Initialized AgentCore with model: {self.model}")
    
    def generate_code(self, prompt: str) -> str:
        """Generate code from a prompt.
        
        Args:
            prompt: The coding prompt
            
        Returns:
            Generated code as a string
            
        Raises:
            Exception: If code generation fails
        """
        logger.debug(f"Generating code for prompt: {prompt[:100]}...")
        
        # Prepare the request
        url = 'https://openrouter.ai/api/v1/chat/completions'
        headers = {
            'Authorization': f'Bearer {self.api_key}',
            'HTTP-Referer': 'https://agent.example',
            'X-Title': 'AI Coding Agent'
        }
        data = {
            'model': self.model,
            'messages': [
                {'role': 'user', 'content': prompt}
            ]
        }
        
        try:
            # Make rate-limited request
            response = self.requester.post(url, json=data, headers=headers)
            
            # Extract code from response
            content = response['choices'][0]['message']['content']
            code = self._extract_code(content)
            
            logger.info("Code generation successful")
            return code
            
        except Exception as e:
            logger.error(f"Code generation failed: {e}")
            raise
    
    def test_connection(self) -> bool:
        """Test the API connection.
        
        Returns:
            True if connection successful, False otherwise
        """
        try:
            test_prompt = "print('Hello, World!')"
            result = self.generate_code(f"Write this exact code: {test_prompt}")
            return "Hello" in result or "print" in result
        except Exception as e:
            logger.error(f"Connection test failed: {e}")
            return False
    
    def _extract_code(self, text: str) -> str:
        """Extract code from LLM response.
        
        Args:
            text: Raw LLM response text
            
        Returns:
            Extracted code
        """
        # Try to match fenced code blocks first
        patterns = [
            r"```(?:python)?\s*(.*?)```",  # Standard code blocks
            r"```\s*(.*?)```",             # Any code blocks
            r"`([^`]+)`",                  # Inline code
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
            if match:
                code = match.group(1).strip()
                if code:  # Make sure we got actual content
                    logger.debug(f"Extracted code using pattern: {pattern}")
                    return code
        
        # If no code blocks found, return the original text
        logger.debug("No code blocks found, returning original text")
        return text.strip()
    
    def update_model(self, model: str) -> None:
        """Update the model being used.
        
        Args:
            model: New model name
        """
        self.model = model
        logger.info(f"Updated model to: {model}")
    
    def get_stats(self) -> dict:
        """Get request statistics.
        
        Returns:
            Dictionary with request statistics
        """
        return {
            'model': self.model,
            'min_delay': self.min_delay,
            'max_retries': self.max_retries,
            'total_requests': getattr(self.requester, '_request_count', 0),
            'failed_requests': getattr(self.requester, '_failed_count', 0),
        }