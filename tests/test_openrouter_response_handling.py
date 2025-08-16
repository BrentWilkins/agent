"""Test OpenRouter API response handling."""

import pytest

from agent.agent_core import AgentCore


class MockRequester:
    """Mock requester for testing different OpenRouter responses."""

    def __init__(self, response_to_return):
        """Initialize mock requester with a response to return.

        Args:
            response_to_return: The response dict to return from post() calls.
        """
        self.response = response_to_return

    def post(self, url, json=None, headers=None):  # noqa: ARG002
        """Mock post method that returns the configured response.

        Args:
            url: Request URL (unused in mock).
            json: Request JSON data (unused in mock).
            headers: Request headers (unused in mock).

        Returns:
            The configured response dict.
        """
        return self.response


class TestOpenRouterResponseHandling:
    """Test suite for OpenRouter API response handling."""

    def test_successful_response(self):
        """Test handling of successful OpenRouter response."""
        success_response = {
            'id': 'gen-test-12345-abcdef',
            'provider': 'TestProvider',
            'model': 'test/test-model:free',
            'object': 'chat.completion',
            'created': 1234567890,
            'choices': [
                {
                    'logprobs': None,
                    'finish_reason': 'stop',
                    'native_finish_reason': 'stop',
                    'index': 0,
                    'message': {
                        'role': 'assistant',
                        'content': (
                            "Here's a simple hello world function:\n\n```python\n"
                            'def hello_world():\n    print("Hello, World!")\n```\n\n'
                            'This function prints a greeting message.'
                        ),
                        'refusal': None,
                        'reasoning': None,
                    },
                }
            ],
            'usage': {'prompt_tokens': 98, 'completion_tokens': 702, 'total_tokens': 800},
        }

        # Create agent with mock requester
        agent = AgentCore(api_key='test', model='test')
        agent.requester = MockRequester(success_response)

        result = agent.generate_code('Write a hello world function')
        assert result == 'def hello_world():\n    print("Hello, World!")'

    def test_timeout_error_response(self):
        """Test handling of 524 timeout error from OpenRouter."""
        timeout_response = {
            'error': {
                'message': 'Provider returned error',
                'code': 524,
                'metadata': {'raw': 'error code: 524', 'provider_name': 'TestProvider'},
            },
            'user_id': 'test_user_12345',
        }

        # Create agent with mock requester
        agent = AgentCore(api_key='test', model='test')
        agent.requester = MockRequester(timeout_response)

        with pytest.raises(TimeoutError) as exc_info:
            agent.generate_code('Write a hello world function')

        error_str = str(exc_info.value)
        assert 'timed out' in error_str
        assert 'TestProvider' in error_str

    def test_server_error_response(self):
        """Test handling of server error responses (502, 503, 504)."""
        server_error_response = {'error': {'message': 'Bad Gateway', 'code': 502, 'metadata': {'provider_name': 'TestProvider'}}}

        agent = AgentCore(api_key='test', model='test')
        agent.requester = MockRequester(server_error_response)

        with pytest.raises(ConnectionError) as exc_info:
            agent.generate_code('Write a hello world function')

        error_str = str(exc_info.value)
        assert 'Server error' in error_str
        assert 'TestProvider' in error_str
        assert '502' in error_str

    def test_client_error_response(self):
        """Test handling of client error response (non-retryable)."""
        client_error_response = {'error': {'message': 'Invalid API key', 'code': 401}}

        agent = AgentCore(api_key='test', model='test')
        agent.requester = MockRequester(client_error_response)

        with pytest.raises(ValueError) as exc_info:
            agent.generate_code('Write a hello world function')

        error_str = str(exc_info.value)
        assert 'Invalid API key' in error_str
        assert 'OPENROUTER_API_KEY' in error_str

    def test_malformed_response_no_choices_no_error(self):
        """Test handling of malformed response (no choices, no error)."""
        malformed_response = {
            'id': 'some-id',
            'object': 'chat.completion',
            # Missing both 'choices' and 'error'
        }

        agent = AgentCore(api_key='test', model='test')
        agent.requester = MockRequester(malformed_response)

        with pytest.raises(ValueError) as exc_info:
            agent.generate_code('Write a hello world function')

        assert 'missing choices' in str(exc_info.value)

    def test_empty_choices_array(self):
        """Test handling of response with empty choices array."""
        empty_choices_response = {'id': 'some-id', 'object': 'chat.completion', 'choices': []}

        agent = AgentCore(api_key='test', model='test')
        agent.requester = MockRequester(empty_choices_response)

        with pytest.raises(ValueError) as exc_info:
            agent.generate_code('Write a hello world function')

        assert 'missing choices' in str(exc_info.value)

    def test_missing_message_content(self):
        """Test handling of response with missing message content."""
        missing_content_response = {
            'id': 'some-id',
            'object': 'chat.completion',
            'choices': [
                {
                    'index': 0,
                    'message': {
                        'role': 'assistant'
                        # Missing 'content' field
                    },
                }
            ],
        }

        agent = AgentCore(api_key='test', model='test')
        agent.requester = MockRequester(missing_content_response)

        with pytest.raises(ValueError) as exc_info:
            agent.generate_code('Write a hello world function')

        assert "missing 'content'" in str(exc_info.value)
