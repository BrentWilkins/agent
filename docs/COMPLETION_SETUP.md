# Shell Completion Setup for Agent CLI

## Installation

The agent CLI is now a proper PyPI package. Install it globally with pipx (recommended):

```bash
# Install pipx if not already installed
brew install pipx

# Install the agent CLI globally
pipx install -e .
```

After installation, the `agent` command will be available globally from any directory.

### Alternative Installation Methods

```bash
# For development with uv (keeps using uv run agent)
uv sync

# For virtual environment installation
python -m venv venv
source venv/bin/activate
pip install -e .
```

## Important: Remove Old Aliases

If you previously set up shell aliases for the agent command, **remove them** from your shell configuration files:

```bash
# Remove these lines from ~/.zshrc or ~/.bashrc if they exist:
# alias agent='/path/to/your/agent/directory/agent'
# alias agent='./agent'
```

After removing aliases, restart your terminal or run `source ~/.zshrc` (or `source ~/.bashrc`).

## Shell Completion

The agent CLI now supports **automatic completion installation** using Typer's built-in functionality:

```bash
# Automatic installation (recommended)
agent --install-completion

# Or for development with uv
uv run agent --install-completion

# Show completion script without installing
agent --show-completion
```

### Manual Installation (Alternative)

If automatic installation doesn't work in your environment:

```bash
# Run the setup script to install completion
./scripts/setup_completion.sh

# Or manually copy the completion file
mkdir -p ~/.zfunc
cp _agent_completion.zsh ~/.zfunc/_agent

# Add to ~/.zshrc if not already present:
fpath=(~/.zfunc $fpath)
autoload -U compinit && compinit
```

### Completion Support

- ✅ **`agent` command**: Full tab completion when package is installed globally
- ✅ **`uv run agent`**: Uses uv's built-in completion system
- ✅ **All subcommands**: `interactive`, `llm generate`, `docker run`, `config show/test`
- ✅ **Options and flags**: `--help`, `--output`, `--model`, etc.

### Setting up uv completion (optional)

For better `uv run agent` completion:

```bash
# Generate uv completion
uv generate-shell-completion zsh > ~/.zfunc/_uv

# Restart terminal or source ~/.zshrc
source ~/.zshrc
```

## Usage

After installation, you can use the agent CLI:

```bash
# With pipx installation (recommended - works globally)
agent --help
agent interactive
agent config show

# LLM commands
agent llm generate "write a hello world function"
agent llm generate "create a sorting algorithm" --output sort.py

# Docker commands
agent docker run my_script.py

# Configuration
agent config test

# For development with uv
uv run agent --help
uv run agent interactive
```

## Advanced Completion (Optional)

For full tab completion support:

1. The completion files are already created:
   - `_agent_completion.zsh` - Zsh completion
   - `scripts/setup_completion.sh` - Automatic setup script

2. Run the setup script:

   ```bash
   ./scripts/setup_completion.sh
   ```

3. Restart your terminal or run:

   ```bash
   source ~/.zshrc
   ```

## Troubleshooting

If you encounter issues:

1. **Command not found**: Make sure the package is installed:

   ```bash
   which agent
   pipx list  # Should show 'agent' in the list
   ```

2. **Permission denied**: If you see permission errors, remove old aliases:

   ```bash
   grep -n "agent" ~/.zshrc  # Check for old aliases
   # Remove any old alias lines manually
   ```

3. **Completion not working**: Restart your terminal after setup:

   ```bash
   source ~/.zshrc
   ```

## Alternative Usage

You can also run the CLI module directly:

```bash
# Run as Python module
uv run python -m agent.main --help
uv run python -m agent.main interactive

# Or if you have the package installed in your environment
python -m agent.main --help  # Only works if agent is installed in current Python env
```
