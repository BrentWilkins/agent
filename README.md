# AI Agent CLI

A modern, interactive CLI for AI-powered code generation and execution using Typer and Rich.

## Quick Start

```bash
# Install the CLI globally (recommended)
brew install pipx  # If not already installed
pipx install -e .

# Install shell completion
agent --install-completion

# Now use the agent command directly
agent interactive

# Or for development with uv
uv sync
uv run agent interactive
```

## Commands

### Interactive Mode

```bash
agent interactive
```

Start an interactive session where you can:

- Generate code from natural language prompts
- Test code automatically in Docker
- Iterate until the code works correctly
- Get rich, colorful output with syntax highlighting

### LLM Commands

```bash
# Generate code from a prompt
agent llm generate "Write a function to calculate fibonacci numbers"

# Save generated code to file
agent llm generate "Create a web scraper" --output scraper.py

# Use a different model
agent llm generate "Write a sorting algorithm" --model "gpt-4"
```

### Docker Commands

```bash
# Run a Python file in Docker
agent docker run my_script.py

# Use a different Docker image
agent docker run my_script.py --image python:3.12
```

### Agent Configuration

```bash
# Show current configuration
agent config show

# Test API connection
agent config test
```

### Conversation Management

The CLI includes sophisticated conversation management with persistent context:

```bash
# Export current conversation
agent conversation export

# Load a previous conversation
agent conversation load conversation_20240814_123456.json

# Clear conversation history
agent conversation clear

# Show conversation summary
agent conversation summary

# Save important information to context
agent conversation save-context "project_requirements" "Build a web scraper for news sites"
```

## Configuration

Set these environment variables in `.env`:

```bash
OPENROUTER_API_KEY=your_api_key_here
MODEL=deepseek/deepseek-chat-v3-0324:free  # Optional, this is the default
```

## Architecture

The application is modular with clean separation of concerns:

- **`cli.py`** - Main CLI interface with Typer and Rich
- **`agent_core.py`** - Core LLM interaction logic
- **`conversation.py`** - Conversation management and persistent context
- **`docker_runner.py`** - Docker execution functionality
- **`rate_limited_request.py`** - HTTP request handling with rate limiting
- **`main.py`** - Simple entry point for backwards compatibility

### Context Management

The conversation system automatically manages:

- **System Prompts** - Stored in `./context/system_prompt.md`
- **Conversation History** - Up to 10 recent messages (configurable)
- **Persistent Context** - Important information saved across sessions
- **Auto-save** - Conversations saved every 5 messages
- **Export/Import** - JSON format for session portability

## Features

- **Rich UI** - Beautiful terminal interface with colors, panels, and progress bars
- **Command Groups** - Organized commands for different functionality
- **Conversation Management** - Persistent conversation history with context saving
- **Smart Context** - Automatic system prompts and saved context integration
- **Session Export/Import** - Save and load conversation sessions
- **Error Handling** - Comprehensive error handling with helpful messages
- **Logging** - Structured logging with Rich formatting
- **Rate Limiting** - Built-in API rate limiting and retry logic
- **Docker Integration** - Safe code execution in isolated containers
- **Interactive Mode** - Conversational interface for iterative development

## Debugging

To debug with breakpoints:

1. Enable debug mode:

   ```bash
   # With global installation
   agent --debug interactive

   # Or with uv for development
   uv run agent --debug interactive
   ```

2. Attach the debugger:
   **Run and Debug → Attach to Agent**

Breakpoints will now trigger as expected.
