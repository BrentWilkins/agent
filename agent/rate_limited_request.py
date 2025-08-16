"""Rate-limited HTTP request handler with exponential backoff.

This module provides the RateLimitedRequester class for making HTTP requests
with built-in rate limiting, retry logic, and exponential backoff to handle
API rate limits gracefully.

Classes:
    RateLimitedRequester: HTTP client with rate limiting and retry capabilities.

Example:
    Basic usage of the RateLimitedRequester:

    ```python
    from rate_limited_request import RateLimitedRequester

    requester = RateLimitedRequester(min_delay=2.0, max_retries=3)
    response = requester.post('https://api.example.com/endpoint', json={'key': 'value'}, headers={'Authorization': 'Bearer token'})
    ```
"""

import time
from typing import Any

import requests

from .logging_config import get_logger

logger = get_logger(__name__)


class RateLimitedRequester:
    """HTTP client with built-in rate limiting and retry logic.

    This class provides a robust HTTP client that automatically handles rate
    limiting by enforcing minimum delays between requests and implementing
    exponential backoff for 429 (Too Many Requests) responses.

    Attributes:
        min_delay (float): Minimum delay between requests in seconds.
        max_retries (int): Maximum number of retry attempts for failed requests.
        backoff_factor (float): Exponential backoff multiplier for retry delays.
        _last_call (float): Timestamp of the last request for rate limiting.

    Example:
        ```python
        # Basic usage
        requester = RateLimitedRequester()
        response = requester.post(url, json=data, headers=headers)

        # Custom configuration
        requester = RateLimitedRequester(min_delay=1.0, max_retries=5, backoff_factor=1.5)
        ```
    """

    def __init__(self, min_delay: float = 1.0, max_retries: int = 3, backoff_factor: float = 2) -> None:
        """Initialize the rate-limited requester.

        Args:
            min_delay (float): Minimum delay between requests in seconds.
                Defaults to 1.0 seconds.
            max_retries (int): Maximum number of retry attempts for 429 responses.
                Defaults to 3 retries.
            backoff_factor (float): Exponential backoff multiplier. Each retry
                waits backoff_factor * (2^attempt) seconds. Defaults to 2.

        Example:
            ```python
            # Conservative rate limiting
            requester = RateLimitedRequester(min_delay=5.0, max_retries=5)

            # Aggressive rate limiting
            requester = RateLimitedRequester(min_delay=1.0, max_retries=2)
            ```
        """
        self.min_delay = min_delay
        self.max_retries = max_retries
        self.backoff_factor = backoff_factor
        self._last_call = 0

    def post(self, url: str, json: dict[str, Any], headers: dict[str, str] | None = None) -> dict[str, Any]:
        """Make a POST request with rate limiting and retry logic.

        Sends a POST request with automatic rate limiting, retry handling for
        429 responses, and exponential backoff. Enforces minimum delay between
        requests and handles HTTP errors appropriately.

        Args:
            url (str): The URL to send the POST request to.
            json (dict): JSON data to send in the request body.
            headers (dict | None): Optional HTTP headers to include in the request.
                If None, only default headers are used.

        Returns:
            dict: JSON response from the server.

        Raises:
            Exception: If maximum retries are exceeded due to 429 responses.
            requests.HTTPError: For other HTTP error status codes.
            requests.RequestException: For network or connection errors.

        Example:
            ```python
            requester = RateLimitedRequester()

            response = requester.post(
                'https://api.example.com/chat', json={'message': 'Hello'}, headers={'Authorization': 'Bearer token123'}
            )
            # Process response as needed
            reply = response['reply']
            ```
        """
        for attempt in range(self.max_retries):
            now = time.time()
            since_last = now - self._last_call
            if since_last < self.min_delay:
                wait = self.min_delay - since_last
                logger.info(f'Throttling: waiting {wait:.1f}s...')
                time.sleep(wait)

            self._last_call = int(time.time())
            logger.debug(f'Sending request to {url}')
            logger.debug(f'Prompt part of message: {json.get("messages", [0, 1])[1]}')

            resp = requests.post(url, json=json, headers=headers, timeout=20)

            # Handle retryable errors
            if resp.status_code == 429:
                error_type = 'Too Many Requests'
            elif resp.status_code in [502, 503, 504, 524]:
                error_type = 'Server Error'
            else:
                error_type = None

            if error_type:
                wait = self.backoff_factor * (2**attempt)
                logger.warning(f'{resp.status_code} {error_type}. Retrying in {wait}s...')
                time.sleep(wait)
                continue

            resp.raise_for_status()
            logger.debug(f'Success: {resp.status_code}')
            response_data: dict[str, Any] = resp.json()
            return response_data

        raise Exception('Too many retries, still getting 429.')
