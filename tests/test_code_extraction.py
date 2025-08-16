"""Test code extraction functionality."""

import pytest

from agent.agent_core import AgentCore


class TestCodeExtraction:
    """Test suite for code extraction from LLM responses."""

    def setup_method(self):
        """Set up test agent."""
        self.agent = AgentCore(api_key='test', model='test')

    def test_python_code_block_extraction(self):
        """Test extraction of Python code blocks."""
        text = """Here's a Python function:
        
```python
def hello_world():
    print("Hello, World!")
    return "success"
```

This function prints a greeting."""

        result = self.agent._extract_code(text)
        expected = 'def hello_world():\n    print("Hello, World!")\n    return "success"'
        assert result == expected

    def test_unsupported_language_extraction(self):
        """Test that unsupported language code blocks raise an error."""
        text = """Here's some HTML:
        
```html
<div class="container">
    <h1>Hello World</h1>
    <p>This is a test</p>
</div>
```

This creates a simple webpage."""

        with pytest.raises(ValueError) as exc_info:
            self.agent._extract_code(text)
        assert 'No Python code found' in str(exc_info.value)

    def test_multiple_code_blocks_python_first(self):
        """Test that Python blocks are preferred when multiple blocks exist."""
        text = """Here's some HTML and Python:
        
```html
<div>HTML content</div>
```

And here's Python:

```python
def test():
    return "python"
```

Choose wisely!"""

        result = self.agent._extract_code(text)
        expected = 'def test():\n    return "python"'
        assert result == expected

    def test_multiple_code_blocks_no_python(self):
        """Test handling when no Python blocks exist."""
        text = """Here's some HTML and JavaScript:
        
```html
<div>HTML content</div>
```

And here's JavaScript:

```javascript
function test() {
    return "javascript";
}
```

No Python here!"""

        with pytest.raises(ValueError) as exc_info:
            self.agent._extract_code(text)
        assert 'No Python code found' in str(exc_info.value)

    def test_inline_code_extraction(self):
        """Test that inline code raises error (no Python blocks)."""
        text = "Use the `print('hello')` function to output text."

        with pytest.raises(ValueError) as exc_info:
            self.agent._extract_code(text)
        assert 'No Python code found' in str(exc_info.value)

    def test_no_code_fallback(self):
        """Test error when no code is found."""
        text = 'This is just plain text with no code blocks or inline code.'

        with pytest.raises(ValueError) as exc_info:
            self.agent._extract_code(text)
        assert 'No Python code found' in str(exc_info.value)

    def test_code_block_without_language(self):
        """Test handling of code blocks without language specification."""
        text = """Here's a generic code block:
        
```
def mystery_function():
    return "unknown language"
```

What language is this?"""

        result = self.agent._extract_code(text)
        expected = 'def mystery_function():\n    return "unknown language"'
        assert result == expected

    def test_mixed_content_with_python_priority(self):
        """Test that Python content is prioritized over other types."""
        text = """First some inline: `console.log('hi')` 

Then HTML:
```html
<p>Hello</p>
```

Finally Python:
```python
print("Python wins!")
```

And more inline: `alert('bye')`"""

        result = self.agent._extract_code(text)
        expected = 'print("Python wins!")'
        assert result == expected

    def test_file_structure_with_python_code(self):
        """Test that file structure blocks are ignored but Python code is found."""
        text = """Here's the project structure:
        
```
my-website/
├── index.html
├── css/
│   └── style.css
├── js/
│   └── script.js
└── images/
```

And here's some actual Python code:

```python
def create_website():
    return "website created"
```

The structure shows the layout."""

        result = self.agent._extract_code(text)
        expected = 'def create_website():\n    return "website created"'
        assert result == expected

    def test_file_structure_block_only(self):
        """Test that file structure blocks alone raise error."""
        text = """Here's the project structure:
        
```
my-website/
├── index.html
├── css/
│   └── style.css
├── js/
│   └── script.js
└── images/
```

The structure shows the layout."""

        with pytest.raises(ValueError) as exc_info:
            self.agent._extract_code(text)
        assert 'No Python code found' in str(exc_info.value)

    def test_html_code_block_raises_error(self):
        """Test that HTML code blocks raise error (no Python)."""
        text = """Here's some HTML code:
        
```html
<!DOCTYPE html>
<html>
<head>
    <title>Test</title>
</head>
<body>
    <h1>Hello World</h1>
</body>
</html>
```

This is actual HTML code."""

        with pytest.raises(ValueError) as exc_info:
            self.agent._extract_code(text)
        assert 'No Python code found' in str(exc_info.value)

    def test_mixed_file_structure_and_code(self):
        """Test handling when both file structure and code blocks exist."""
        text = """Project structure:
        
```
project/
├── src/
│   └── main.py
└── tests/
```

And the main code:

```python
def main():
    print("Hello from main!")
    return 0
```

File structure above, code below."""

        result = self.agent._extract_code(text)
        expected = 'def main():\n    print("Hello from main!")\n    return 0'
        assert result == expected
