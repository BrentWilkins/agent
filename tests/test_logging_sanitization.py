"""Test logging sanitization functionality."""

from agent.logging_config import sanitize_for_logging


class TestLoggingSanitization:
    """Test suite for logging data sanitization."""

    def test_sanitize_simple_string(self):
        """Test sanitization of simple strings."""
        short_text = 'Hello world'
        result = sanitize_for_logging(short_text)
        assert result == 'Hello world'

        long_text = 'A' * 150
        result = sanitize_for_logging(long_text, max_length=100)
        assert 'truncated, total: 150 chars' in result
        assert len(result.split('...')[0]) == 100

    def test_sanitize_sensitive_keys(self):
        """Test redaction of sensitive keys."""
        data = {
            'api_key': 'sk-1234567890abcdef',
            'user_id': 'user_31FbkQHfKYQ6q1gitoDfV90fdbt',
            'id': 'gen-1755278498-WKqFli790xPHFJHbffO6',
            'message': 'This is safe content',
            'token': 'secret_token_value',
        }

        result = sanitize_for_logging(data)

        # Check that sensitive values are redacted
        assert 'sk-1***cdef' in result  # api_key partially redacted
        assert 'user***fdbt' in result  # user_id partially redacted
        assert 'gen-***ffO6' in result  # id partially redacted
        assert '***' in result  # token fully redacted (short)

        # Check that safe content is preserved
        assert 'This is safe content' in result

    def test_sanitize_openrouter_response(self):
        """Test sanitization of OpenRouter API response structure."""
        response = {
            'id': 'gen-1755278498-WKqFli790xPHFJHbffO6',
            'provider': 'TestProvider',
            'model': 'test/test-model:free',
            'object': 'chat.completion',
            'created': 1234567890,
            'choices': [
                {
                    'logprobs': None,
                    'finish_reason': 'stop',
                    'index': 0,
                    'message': {
                        'role': 'assistant',
                        'content': 'def hello():\n    print("Hello, World!")\n    return "success"',
                        'refusal': None,
                    },
                }
            ],
            'usage': {'prompt_tokens': 98, 'completion_tokens': 50, 'total_tokens': 148},
        }

        result = sanitize_for_logging(response)

        # Check that ID is redacted
        assert 'gen-***ffO6' in result

        # Check that provider is redacted (contains 'provider' keyword)
        assert 'Test***ider' in result

        # Check that safe content is preserved but potentially truncated
        assert 'chat.completion' in result
        assert 'def hello' in result or 'truncated' in result

    def test_sanitize_error_response(self):
        """Test sanitization of error response."""
        error_response = {
            'error': {
                'message': 'Provider returned error',
                'code': 524,
                'metadata': {'raw': 'error code: 524', 'provider_name': 'TestProvider'},
            },
            'user_id': 'user_test_12345',
        }

        result = sanitize_for_logging(error_response)

        # Check that user_id is redacted
        assert 'user***2345' in result

        # Check that error info is preserved
        assert 'Provider returned error' in result
        assert '524' in result
        # provider_name gets redacted because it contains 'provider'
        assert 'Test***ider' in result

    def test_sanitize_long_list(self):
        """Test sanitization of long lists."""
        long_list = [f'item_{i}' for i in range(10)]
        result = sanitize_for_logging(long_list)

        # Should only show first 3 items plus count
        assert 'item_0' in result
        assert 'item_1' in result
        assert 'item_2' in result
        assert '7 more items' in result
        assert 'item_9' not in result

    def test_sanitize_nested_structure(self):
        """Test sanitization of nested data structures."""
        nested_data = {
            'config': {'api_key': 'secret_key_12345', 'settings': {'timeout': 30, 'user_id': 'nested_user_id_67890'}},
            'data': ['item1', 'item2', 'item3', 'item4', 'item5'],
        }

        result = sanitize_for_logging(nested_data)

        # Check nested sensitive data is redacted
        assert 'secr***2345' in result
        assert 'nest***7890' in result  # Gets truncated to show last 4 chars

        # Check that safe nested data is preserved
        assert '30' in result
        assert 'item1' in result
        assert '2 more items' in result

    def test_sanitize_custom_sensitive_keys(self):
        """Test sanitization with custom sensitive keys."""
        data = {'custom_secret': 'should_be_hidden', 'normal_field': 'should_be_visible', 'api_key': 'default_sensitive'}

        custom_keys = {'custom_secret'}
        result = sanitize_for_logging(data, sensitive_keys=custom_keys)

        # Only custom_secret should be redacted
        assert '***' in result
        assert 'should_be_visible' in result
        assert 'default_sensitive' in result  # api_key not in custom set

    def test_sanitize_exception_handling(self):
        """Test sanitization handles problematic objects gracefully."""

        class ProblematicObject:
            def __str__(self):
                raise Exception('Cannot serialize')

        result = sanitize_for_logging(ProblematicObject())
        assert 'ProblematicObject object - unable to sanitize safely' in result

    def test_sanitize_max_length_enforcement(self):
        """Test that max_length is enforced even after sanitization."""
        # Create a structure that would be long even after sanitization
        large_data = {f'field_{i}': f'value_{i}' * 20 for i in range(50)}

        result = sanitize_for_logging(large_data, max_length=50)

        # Should be truncated at the final step
        assert 'truncated' in result
        assert len(result) < 200  # Should be much shorter than original
