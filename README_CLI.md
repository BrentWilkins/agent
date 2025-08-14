# AI Agent CLI

A modern, interactive CLI for AI-powered code generation and execution using Typer and Rich.

## 🚀 Quick Start

```bash
# Install dependencies
pip install -e .

# Start interactive mode
python cli.py interactive

# Or use the main entry point
python main.py

# Or if installed as package
agent interactive
```

## 📋 Commands

### Interactive Mode

```bash
python cli.py interactive
```

Start an interactive session where you can:

- Generate code from natural language prompts
- Test code automatically in Docker
- Iterate until the code works correctly
- Get rich, colorful output with syntax highlighting

### LLM Commands

```bash
# Generate code from a prompt
python cli.py llm generate "Write a function to calculate fibonacci numbers"

# Save generated code to file
python cli.py llm generate "Create a web scraper" --output scraper.py

# Use a different model
python cli.py llm generate "Write a sorting algorithm" --model "gpt-4"
```

### Docker Commands

```bash
# Run a Python file in Docker
python cli.py docker run my_script.py

# Use a different Docker image
python cli.py docker run my_script.py --image python:3.12
```

### Configuration

```bash
# Show current configuration
python cli.py config show

# Test API connection
python cli.py config test
```

## 🛠️ Architecture

The application is now modular with clean separation of concerns:

- **`cli.py`** - Main CLI interface with Typer and Rich
- **`agent_core.py`** - Core LLM interaction logic
- **`docker_runner.py`** - Docker execution functionality
- **`rate_limited_request.py`** - HTTP request handling with rate limiting
- **`main.py`** - Simple entry point for backwards compatibility

## 🎨 Features

- **Rich UI** - Beautiful terminal interface with colors, panels, and progress bars
- **Command Groups** - Organized commands for different functionality
- **Error Handling** - Comprehensive error handling with helpful messages
- **Logging** - Structured logging with Rich formatting
- **Rate Limiting** - Built-in API rate limiting and retry logic
- **Docker Integration** - Safe code execution in isolated containers
- **Interactive Mode** - Conversational interface for iterative development

## 🔧 Configuration

Set these environment variables:

```bash
OPENROUTER_API_KEY=your_api_key_here
MODEL=deepseek/deepseek-chat-v3-0324:free  # Optional, this is the default
```

## 📁 File Structure

```text
├── cli.py                 # Main CLI application
├── agent_core.py          # LLM interaction core
├── docker_runner.py       # Docker execution
├── rate_limited_request.py # HTTP utilities
├── main.py               # Entry point
├── agent_legacy.py       # Old monolithic version (backup)
└── agent_workspace/      # Temporary files for Docker
```

## Examples

### Interactive Session

```bash
$ python cli.py interactive

AI Agent Interactive Mode
Generate code, test it, and iterate until it works!

What would you like me to code? Write a function to reverse a string

Generated Code (Attempt 1):
┌─────────────────────────────────────────┐
│ def reverse_string(s):                  │
│     return s[::-1]                      │
│                                         │
│ print(reverse_string("hello"))          │
└─────────────────────────────────────────┘

Run this code in Docker? [Y/n]: y

Execution Result:
┌─────────────────────────────────────────┐
│ olleh                                   │
└─────────────────────────────────────────┘

✅ Success! Code executed without errors.
```

### One-shot Generation

```bash
$ python cli.py llm generate "Create a simple calculator class"

Generated Code:
┌─────────────────────────────────────────┐
│ class Calculator:                       │
│     def add(self, a, b):               │
│         return a + b                    │
│     # ... more methods                  │
└─────────────────────────────────────────┘
```

## 🔍 Debugging

Enable verbose logging:

```bash
python cli.py --verbose interactive
```

Enable debug mode (waits for debugger):

```bash
python cli.py --debug interactive
```
